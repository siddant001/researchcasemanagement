"""Login, logout and admin-only user management views."""
from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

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

    def form_invalid(self, form):
        # Audit every real failed attempt exactly once. authenticate() runs a
        # single time (inside the auth form's clean()), so django-axes also
        # counts one failure per POST — the documented 5-attempt lockout is
        # now literally 5 attempts.
        username = self.request.POST.get("username", "").strip()
        password = self.request.POST.get("password", "")
        if username and password:
            log_action(self.request, action="LOGIN",
                       detail=f"Failed login attempt for '{username}'")
        return super().form_invalid(form)


class LogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("accounts:login")

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST" and request.user.is_authenticated:
            log_action(request, action="LOGOUT", detail=f"User {request.user.username} logged out")
        return super().dispatch(request, *args, **kwargs)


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
            new_role = form.cleaned_data["role"]
            new_active = form.cleaned_data["is_active"]

            # SA-012: administrators cannot change their own role or active
            # status. Every editor is admin-capable, so self-demotion is the
            # one path that can leave the platform with zero administrators
            # (unrecoverable without database access). Profile fields and
            # password changes for the editor's own account still work.
            if user_obj.pk == request.user.pk and (new_role != user_obj.role or new_active != user_obj.is_active):
                messages.error(
                    request,
                    "You cannot change your own role or active status. "
                    "Ask another administrator to make this change.",
                )
                return redirect("accounts:user_edit", pk=pk)

            user_obj.first_name = form.cleaned_data["first_name"]
            user_obj.last_name = form.cleaned_data["last_name"]
            user_obj.email = form.cleaned_data["email"]
            user_obj.role = new_role
            user_obj.is_active = new_active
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
