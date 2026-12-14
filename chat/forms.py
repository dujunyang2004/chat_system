"""Формы регистрации и входа пользователей."""

import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError

from .i18n import BILINGUAL


def _t(lang: str) -> dict:
    """Возвращает словарь двуязычных подписей."""
    return BILINGUAL


class LoginForm(AuthenticationForm):
    """Форма входа с двуязычными подписями и сообщениями об ошибках."""

    def __init__(self, request=None, *args, lang="zh", **kwargs):
        self.lang = lang
        super().__init__(request=request, *args, **kwargs)
        labels = _t(lang)

        self.fields["username"].label = labels["username"]
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "placeholder": labels["username_placeholder"],
                "autofocus": True,
            }
        )
        self.fields["username"].error_messages["required"] = labels["username_required"]
        self.fields["password"].label = labels["password"]
        self.fields["password"].widget.attrs.update(
            {
                "autocomplete": "current-password",
                "placeholder": labels["password_placeholder"],
            }
        )
        self.fields["password"].error_messages["required"] = labels["password_required"]
        self.error_messages["invalid_login"] = labels["invalid_login"]
        self.error_messages["inactive"] = labels["inactive_account"]


class RegisterForm(forms.Form):
    """Форма регистрации с проверкой имени пользователя и пароля."""

    username = forms.CharField()
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)

    def __init__(self, *args, lang="zh", **kwargs):
        self.lang = lang
        super().__init__(*args, **kwargs)
        labels = _t(lang)

        self.fields["username"].label = labels["username"]
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "placeholder": labels["username_placeholder"],
                "maxlength": 150,
                "autofocus": True,
            }
        )
        self.fields["username"].error_messages["required"] = labels["username_required"]

        self.fields["password1"].label = labels["password"]
        self.fields["password1"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "placeholder": labels["password_placeholder"],
            }
        )
        self.fields["password1"].error_messages["required"] = labels["password_required"]

        self.fields["password2"].label = labels["password2"]
        self.fields["password2"].widget.attrs.update(
            {
                "autocomplete": "new-password",
                "placeholder": labels["password2_placeholder"],
            }
        )
        self.fields["password2"].error_messages["required"] = labels["password2_required"]

    def clean_username(self):
        """Проверяет формат имени пользователя и его уникальность."""
        labels = _t(self.lang)
        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise ValidationError(labels["username_required"])
        if len(username) > 150:
            raise ValidationError(labels["username_too_long"])
        if not re.fullmatch(r"[\w.@+-]+", username):
            raise ValidationError(labels["username_invalid"])

        User = get_user_model()
        username = User.normalize_username(username)
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(labels["username_taken"])
        return username

    def clean_password1(self):
        """Проверяет минимальную длину и состав пароля."""
        labels = _t(self.lang)
        password = self.cleaned_data.get("password1") or ""
        if not password:
            raise ValidationError(labels["password_required"])
        if len(password) < 8:
            raise ValidationError(labels["password_too_short"])
        if password.isdigit():
            raise ValidationError(labels["password_all_numeric"])
        return password

    def clean(self):
        """Проверяет совпадение двух введённых паролей."""
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", _t(self.lang)["password_mismatch"])
        return cleaned_data

    def save(self):
        """Создаёт пользователя с хешированным паролем."""
        User = get_user_model()
        return User.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password1"],
        )
