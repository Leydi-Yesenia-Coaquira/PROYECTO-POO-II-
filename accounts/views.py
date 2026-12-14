from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils.http import url_has_allowed_host_and_scheme
from mype_core.infrastructure.django_repos import DjangoAuditRepository
from .forms import UserLoginForm, UserForm, ProfileForm
from .models import AuditLog, StoreSettings

User = get_user_model()


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect('home')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = UserLoginForm()
    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'accounts/profile.html', {'form': form})


@login_required
def user_list(request):
    if not request.user.has_user_management_access():
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('home')

    query = request.GET.get('q', '')
    role_filter = request.GET.get('role', '')
    status_filter = request.GET.get('status', '')

    users = User.objects.all()

    if query:
        users = users.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query)
        )
    if role_filter:
        users = users.filter(role=role_filter)
    if status_filter == 'active':
        users = users.filter(is_active_staff=True)
    elif status_filter == 'inactive':
        users = users.filter(is_active_staff=False)

    paginator = Paginator(users, 20)
    page = request.GET.get('page')
    users = paginator.get_page(page)

    return render(request, 'accounts/user_list.html', {
        'users': users,
        'query': query,
        'role_filter': role_filter,
        'status_filter': status_filter,
    })


@login_required
def user_create(request):
    if not request.user.has_user_management_access():
        messages.error(request, 'You do not have permission.')
        return redirect('home')

    if request.method == 'POST':
        form = UserForm(request.POST)
        if form.is_valid():
            new_user = form.save()
            DjangoAuditRepository().registrar(
                request.user,
                accion='CREATE_USER',
                entidad='User',
                entidad_id=str(new_user.id),
                detalles=f'Usuario creado: {new_user.username} ({new_user.role})',
            )
            messages.success(request, 'User created successfully.')
            return redirect('user_list')
    else:
        form = UserForm()
    return render(request, 'accounts/user_form.html', {'form': form, 'title': 'Create User'})


@login_required
def user_edit(request, pk):
    if not request.user.has_user_management_access():
        messages.error(request, 'You do not have permission.')
        return redirect('home')

    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'User updated successfully.')
            return redirect('user_list')
    else:
        form = UserForm(instance=user_obj)
    return render(request, 'accounts/user_form.html', {'form': form, 'title': 'Edit User', 'user_obj': user_obj})


@login_required
def user_delete(request, pk):
    if not request.user.has_user_management_access():
        return JsonResponse({'error': 'Permission denied'}, status=403)

    if request.method == 'POST':
        user_obj = get_object_or_404(User, pk=pk)
        if user_obj == request.user:
            return JsonResponse({'error': 'Cannot delete yourself'}, status=400)
        user_obj.is_active_staff = False
        user_obj.save()
        return JsonResponse({'success': True})
    return JsonResponse({'error': 'Invalid request'}, status=400)


@login_required
def settings_view(request):
    if not request.user.has_settings_access():
        messages.error(request, 'You do not have permission.')
        return redirect('home')

    store_settings = StoreSettings.load()

    if request.method == 'POST':
        store_settings.store_name = request.POST.get('store_name', store_settings.store_name)
        store_settings.address = request.POST.get('address', store_settings.address)
        store_settings.phone = request.POST.get('phone', store_settings.phone)
        store_settings.email = request.POST.get('email', store_settings.email)
        store_settings.currency = request.POST.get('currency', store_settings.currency)
        store_settings.tax_rate = request.POST.get('tax_rate', store_settings.tax_rate)
        store_settings.invoice_prefix = request.POST.get('invoice_prefix', store_settings.invoice_prefix)
        store_settings.receipt_footer = request.POST.get('receipt_footer', store_settings.receipt_footer)
        if request.FILES.get('store_logo'):
            store_settings.store_logo = request.FILES['store_logo']
        store_settings.save()
        messages.success(request, 'Settings updated successfully.')
        return redirect('settings')

    return render(request, 'accounts/settings.html', {'store_settings': store_settings})


def custom_404(request, exception):
    return render(request, 'errors/404.html', status=404)


def custom_403(request, exception):
    return render(request, 'errors/403.html', status=403)


def custom_500(request):
    return render(request, 'errors/500.html', status=500)


@login_required
def audit_log_view(request):
    if not request.user.has_user_management_access():
        messages.error(request, 'No tiene permisos para ver la auditoría.')
        return redirect('home')
    logs = AuditLog.objects.select_related('user').all()[:200]
    return render(request, 'accounts/audit_log.html', {'logs': logs})
