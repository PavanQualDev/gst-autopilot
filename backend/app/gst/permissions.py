from enum import Enum


class Role(str, Enum):
    SUPER_ADMIN = "super_admin"
    CA_FIRM_ADMIN = "ca_firm_admin"
    CA_ACCOUNTANT = "ca_accountant"
    COMPANY_ADMIN = "company_admin"
    COMPANY_ACCOUNTANT = "company_accountant"
    REVIEWER = "reviewer"
    READ_ONLY = "read_only"


class Permission(str, Enum):
    DASHBOARD_READ = "dashboard:read"
    COMPANY_READ = "company:read"
    COMPANY_WRITE = "company:write"
    GSTIN_READ = "gstin:read"
    GSTIN_WRITE = "gstin:write"
    USER_READ = "user:read"
    USER_MANAGE = "user:manage"
    ASSIGNMENT_MANAGE = "assignment:manage"
    AUDIT_READ = "audit:read"


_READ = {
    Permission.DASHBOARD_READ,
    Permission.COMPANY_READ,
    Permission.GSTIN_READ,
    Permission.USER_READ,
    Permission.AUDIT_READ,
}

ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.SUPER_ADMIN: set(Permission),
    Role.CA_FIRM_ADMIN: _READ
    | {
        Permission.COMPANY_WRITE,
        Permission.GSTIN_WRITE,
        Permission.USER_MANAGE,
        Permission.ASSIGNMENT_MANAGE,
    },
    Role.CA_ACCOUNTANT: set(_READ),
    Role.COMPANY_ADMIN: _READ
    | {Permission.COMPANY_WRITE, Permission.GSTIN_WRITE, Permission.USER_MANAGE},
    Role.COMPANY_ACCOUNTANT: _READ | {Permission.GSTIN_WRITE},
    Role.REVIEWER: set(_READ),
    Role.READ_ONLY: set(_READ),
}

ROLE_RANK: dict[Role, int] = {
    Role.SUPER_ADMIN: 100,
    Role.CA_FIRM_ADMIN: 80,
    Role.COMPANY_ADMIN: 70,
    Role.CA_ACCOUNTANT: 50,
    Role.COMPANY_ACCOUNTANT: 50,
    Role.REVIEWER: 40,
    Role.READ_ONLY: 10,
}

FIRM_ASSIGNABLE = {Role.CA_ACCOUNTANT, Role.REVIEWER, Role.READ_ONLY}
COMPANY_INVITE_ROLES = {
    Role.COMPANY_ADMIN,
    Role.COMPANY_ACCOUNTANT,
    Role.REVIEWER,
    Role.READ_ONLY,
}
FIRM_INVITE_ROLES = {
    Role.CA_FIRM_ADMIN,
    Role.CA_ACCOUNTANT,
    Role.REVIEWER,
    Role.READ_ONLY,
}


def permissions_for(role: Role) -> set[Permission]:
    return ROLE_PERMISSIONS[role]


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]
