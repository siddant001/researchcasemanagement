"""Login, logout and admin-only user management views."""
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme

from core.access import admin_required
from core.audit import log_action

from .forms import UserCreateForm, UserEditForm

User = get_user_model()


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        log_action(self.request, action="LOGIN", detail=f"User {self.request.user.username} logged in")
        return response


class LogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("accounts:login")

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST" and request.user.is_authenticated:
            log_action(request, action="LOGOUT", detail=f"User {request.user.username} logged out")
        return super().dispatch(request, *args, **kwargs)


def _safe_next(request):
    """Allow ?next= only to same-host URLs (defends against open redirect)."""
    candidate = request.POST.get("next") or request.GET.get("next")
    if candidate and url_has_allowed_host_and_scheme(candidate, allowed_hosts={request.get_host()}):
        return candidate
    return None


def custom_login(request):
    """LoginView wrapper that also audits ordinary failed attempts.

    django-axes raises PermissionDenied inside authenticate() when an
    account is locked out, producing the 403 before this view runs; here we
    record the plain failed-attempt case only.
    """
    if request.method == "POST" and not request.user.is_authenticated:
        from django.contrib.auth import authenticate

        username = request.POST.get("username", "")
        user = authenticate(request, username=username, password=request.POST.get("password", ""))
        if user is None:
            log_action(request, action="LOGIN", detail=f"Failed login attempt for '{username}'")
    return LoginView.as_view()(request)


@admin_required
def user_list(request):
    users = User.objects.order_by("username")
    return render(request, "accounts/user_list.html", {"users": users})


@admin_required
def user_create(request):
    if request.method == "POST":
        form = UserCreateForm(request.POST)
        if form.is_valid():
            user = User(
                username=form.cleaned_data["username"],
                first_name=form.cleaned_data["first_name"],
                last_name=form.cleaned_data["last_name"],
                email=form.cleaned_data["email"],
                role=form.cleaned_data["role"],
                is_active=form.cleaned_data["is_active"],
            )
            user.set_password(form.cleaned_data["password1"])
            user.save()
            log_action(request, action="USER_MANAGE", target_type="user", target_id=user.pk,
                       detail=f"Created user '{user.username}' with role {user.role}")
            messages.success(request, f"User '{user.username}' created.")
            return redirect("accounts:user_list")
    else:
        form = UserCreateForm()
    return render(request, "accounts/user_form.html", {"form": form, "mode": "create", "user_obj": None})


@admin_required
def user_edit(request, pk):
    user_obj = User.objects.filter(pk=pk).first()
    if user_obj is None:
        messages.error(request, "User not found.")
        return redirect("accounts:user_list")

    if request.method == "POST":
        form = UserEditForm(request.POST)
        if form.is_valid():
            user_obj.first_name = form.cleaned_data["first_name"]
            user_obj.last_name = form.cleaned_data["last_name"]
            user_obj.email = form.cleaned_data["email"]
            user_obj.role = form.cleaned_data["role"]
            user_obj.is_active = form.cleaned_data["is_active"]
            changed_password = False
            if form.cleaned_data.get("new_password"):
                user_obj.set_password(form.cleaned_data["new_password"])
                changed_password = True
            user_obj.save()
            if user_obj.pk == request.user.pk and changed_password:
                update_session_auth_hash(request, user_obj)
            log_action(request, action="USER_MANAGE", target_type="user", target_id=user_obj.pk,
                       detail=f"Edited user '{user_obj.username}' (role {user_obj.role}"
                              + (", password reset" if changed_password else "") + ")")
            messages.success(request, f"User '{user_obj.username}' updated.")
            return redirect("accounts:user_list")
    else:
        form = UserEditForm(initial={
            "first_name": user_obj.first_name,
            "last_name": user_obj.last_name,
            "email": user_obj.email,
            "role": user_obj.role,
            "is_active": user_obj.is_active,
        })
    return render(request, "accounts/user_form.html", {"form": form, "mode": "edit", "user_obj": user_obj})
