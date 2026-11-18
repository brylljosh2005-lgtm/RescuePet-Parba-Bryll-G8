from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import RegistrationForm
from .models import User


def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your account has been created. Please log in.')
            return redirect('login')
    else:
        form = RegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard_redirect')
        messages.error(request, 'Incorrect email address or password.')
    return render(request, 'accounts/login.html')


@login_required
def logout_view(request):
    if request.method == 'POST':
        logout(request)
    return redirect('home')


@login_required
def dashboard_redirect(request):
    if request.user.role == User.Role.RESCUER:
        return redirect('rescuer_dashboard')
    return redirect('community_dashboard')


@login_required
def community_dashboard(request):
    if request.user.role != User.Role.COMMUNITY:
        return redirect('rescuer_dashboard')
    return render(request, 'accounts/community_dashboard.html')


@login_required
def rescuer_dashboard(request):
    if request.user.role != User.Role.RESCUER:
        return redirect('community_dashboard')
    return render(request, 'accounts/rescuer_dashboard.html')
