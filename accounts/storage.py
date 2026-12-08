import errno
import json
import mimetypes
import posixpath
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class SupabaseStorage(Storage):
    """Django Storage backend backed by a public Supabase Storage bucket."""

    def __init__(self, supabase_url=None, service_role_key=None, bucket=None):
        self.supabase_url = (supabase_url or settings.SUPABASE_URL).rstrip('/')
        self.service_role_key = service_role_key or settings.SUPABASE_SERVICE_ROLE_KEY
        self.bucket = bucket or settings.SUPABASE_STORAGE_BUCKET
        if not (self.supabase_url and self.service_role_key and self.bucket):
            raise ImproperlyConfigured(
                'SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, and SUPABASE_STORAGE_BUCKET '
                'must be configured to use SupabaseStorage.'
            )

    def _normalize_name(self, name):
        cleaned = posixpath.normpath(name.replace('\\', '/')).lstrip('/')
        if cleaned in ('', '.') or cleaned.startswith('../'):
            raise ValueError(f'Invalid storage path: {name}')
        return cleaned

    def _encoded_path(self, name):
        return quote(self._normalize_name(name), safe='/')

    def _headers(self, extra=None):
        headers = {
            'Authorization': f'Bearer {self.service_role_key}',
            'apikey': self.service_role_key,
        }
        if extra:
            headers.update(extra)
        return headers

    def _request(self, method, url, data=None, headers=None, timeout=30):
        request_headers = {'Connection': 'close'}
        if headers:
            request_headers.update(headers)
        req = Request(
            url,
            data=data,
            headers=self._headers(request_headers),
            method=method,
        )
        return urlopen(
            req,
            timeout=timeout,
            context=ssl.create_default_context(),
        )

    @staticmethod
    def _is_missing_bucket_error(error):
        body = error.read().decode('utf-8', errors='replace').lower()
        return 'bucket not found' in body or 'bucket does not exist' in body

    @staticmethod
    def _is_transient_url_error(error):
        reason = error.reason
        return (
            isinstance(reason, (TimeoutError, ConnectionError))
            or getattr(reason, 'winerror', None) in (10053, 10054, 10060)
            or getattr(reason, 'errno', None) in (
                errno.ECONNABORTED,
                errno.ECONNRESET,
                errno.ETIMEDOUT,
            )
        )

    def _create_bucket(self):
        url = f'{self.supabase_url}/storage/v1/bucket'
        payload = json.dumps({
            'id': self.bucket,
            'name': self.bucket,
            'public': True,
        }).encode('utf-8')
        network_failures = 0
        while True:
            try:
                with self._request(
                    'POST',
                    url,
                    data=payload,
                    headers={
                        'Content-Type': 'application/json',
                        'Accept': 'application/json',
                    },
                ):
                    pass
                return
            except HTTPError as exc:
                body = exc.read().decode('utf-8', errors='replace').lower()
                if exc.code == 409 or (
                    exc.code == 400 and 'already exists' in body
                ):
                    return
                raise
            except URLError as exc:
                if (
                    not self._is_transient_url_error(exc)
                    or network_failures >= 2
                ):
                    raise
                time.sleep(0.5 * (2 ** network_failures))
                network_failures += 1

    def _open(self, name, mode='rb'):
        encoded = self._encoded_path(name)
        bucket = quote(self.bucket, safe='')
        url = f'{self.supabase_url}/storage/v1/object/authenticated/{bucket}/{encoded}'
        try:
            with self._request('GET', url) as response:
                return ContentFile(response.read(), name=name)
        except HTTPError as exc:
            if exc.code in (400, 404):
                raise FileNotFoundError(f'File not found in Supabase Storage: {name}') from exc
            raise

    def _save(self, name, content):
        normalized = self._normalize_name(name)
        encoded = quote(normalized, safe='/')
        content.seek(0)
        payload = content.read()
        content_type = (
            getattr(content, 'content_type', None)
            or mimetypes.guess_type(normalized)[0]
            or 'application/octet-stream'
        )
        bucket = quote(self.bucket, safe='')
        url = f'{self.supabase_url}/storage/v1/object/{bucket}/{encoded}'
        bucket_created = False
        network_failures = 0
        try:
            while True:
                try:
                    with self._request(
                        'POST',
                        url,
                        data=payload,
                        headers={
                            'Content-Type': content_type,
                            'x-upsert': 'true',
                        },
                    ):
                        pass
                    break
                except HTTPError as exc:
                    if (
                        not bucket_created
                        and exc.code in (400, 404)
                        and self._is_missing_bucket_error(exc)
                    ):
                        self._create_bucket()
                        bucket_created = True
                        continue
                    raise
                except URLError as exc:
                    if (
                        not self._is_transient_url_error(exc)
                        or network_failures >= 2
                    ):
                        raise
                    time.sleep(0.5 * (2 ** network_failures))
                    network_failures += 1
        except (HTTPError, URLError) as exc:
            raise OSError(f'Failed to upload {normalized} to Supabase Storage: {exc}') from exc
        return normalized

    def delete(self, name):
        if not name:
            return
        encoded = self._encoded_path(name)
        bucket = quote(self.bucket, safe='')
        url = f'{self.supabase_url}/storage/v1/object/{bucket}/{encoded}'
        try:
            with self._request('DELETE', url):
                pass
        except HTTPError as exc:
            if exc.code not in (400, 404):
                raise OSError(f'Failed to delete {name} from Supabase Storage: {exc}') from exc

    def exists(self, name):
        if not name:
            return False
        encoded = self._encoded_path(name)
        bucket = quote(self.bucket, safe='')
        url = f'{self.supabase_url}/storage/v1/object/info/authenticated/{bucket}/{encoded}'
        try:
            with self._request('GET', url):
                return True
        except HTTPError as exc:
            if exc.code in (400, 404):
                return False
            raise

    def url(self, name):
        encoded = self._encoded_path(name)
        bucket = quote(self.bucket, safe='')
        return f'{self.supabase_url}/storage/v1/object/public/{bucket}/{encoded}'

    def size(self, name):
        encoded = self._encoded_path(name)
        bucket = quote(self.bucket, safe='')
        url = f'{self.supabase_url}/storage/v1/object/authenticated/{bucket}/{encoded}'
        try:
            with self._request('HEAD', url) as response:
                length = response.headers.get('Content-Length')
                return int(length) if length is not None else 0
        except HTTPError as exc:
            if exc.code in (400, 404):
                raise FileNotFoundError(f'File not found in Supabase Storage: {name}') from exc
            raise
