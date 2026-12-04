"""DRF permission that enforces granular platform permissions.

A view declares the permission code(s) it needs; this checks the requesting
user's effective permissions (resolved from their roles, with inheritance).
Superusers bypass. Business modules will reuse this exact mechanism.
"""

from __future__ import annotations

import logging
from typing import Any

from rest_framework.permissions import BasePermission

logger = logging.getLogger("platform.permissions")


class _PublicToAuthenticated:
    """Explicit sentinel marking a view/action as open to any signed-in user."""

    def __repr__(self) -> str:
        return "PUBLIC_TO_AUTHENTICATED"


PUBLIC_TO_AUTHENTICATED = _PublicToAuthenticated()


def required_permissions(perms: Any):
    """Decorator for @api_view function views to declare `required_permissions`."""

    def decorator(func):
        target = getattr(func, "view_class", None) or getattr(func, "cls", None)
        if target is not None:
            target.required_permissions = perms
        func.required_permissions = perms
        return func

    return decorator


class HasPlatformPermission(BasePermission):
    """Fail-closed DRF permission that enforces granular platform permissions.

    Reads `required_permissions` from the view. Forms supported:
    - `required_permissions = "users.read"`
    - `required_permissions = PUBLIC_TO_AUTHENTICATED`
    - `required_permissions = {"list": "users.read", "create": "users.write"}`
    - `required_permissions = {"default": "users.read", "create": "users.write"}`

    If `required_permissions` is missing or no permission resolves for the
    action/method, access is denied and a warning naming the view is logged.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request: Any, view: Any) -> bool:
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return False
        if getattr(user, "is_superuser", False):
            return True
        http_method_names = getattr(view, "http_method_names", None)
        if http_method_names is not None and request.method.lower() not in http_method_names:
            # Let DRF reject disallowed HTTP methods with 405 Method Not Allowed
            # instead of masking them behind 403 Forbidden.
            return True

        required = getattr(view, "required_permissions", None)
        if required is PUBLIC_TO_AUTHENTICATED:
            return True
        if not required:
            logger.warning(
                "HasPlatformPermission denied: %s.%s defines no required_permissions.",
                type(view).__module__,
                type(view).__name__,
            )
            return False

        action = getattr(view, "action", None)
        code = self._resolve_code(required, action, request.method)
        if code is PUBLIC_TO_AUTHENTICATED:
            return True
        if code is None:
            logger.warning(
                "HasPlatformPermission denied: %s.%s has no mapping for action=%r method=%s.",
                type(view).__module__,
                type(view).__name__,
                action,
                request.method,
            )
            return False
        return user.has_platform_permission(code)

    def has_object_permission(self, request: Any, view: Any, obj: Any) -> bool:
        """Optional object-level authorization hook (Z3).

        Views needing row/object ownership or department checks define:
            def object_scope(self, user, obj) -> bool: ...
        """
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return False
        if getattr(user, "is_superuser", False):
            return True
        hook = getattr(view, "object_scope", None)
        if callable(hook):
            return bool(hook(user, obj))
        return True

    @staticmethod
    def _resolve_code(required: Any, action: str | None, method: str) -> Any:
        if isinstance(required, (str, _PublicToAuthenticated)):
            return required
        if isinstance(required, dict):
            if action and action in required:
                return required[action]
            if method in required:
                return required[method]
            return required.get("default")
        return None
