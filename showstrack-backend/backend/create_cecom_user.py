"""
Script idempotente para crear el rol 'cecom' y el usuario 'cecom' (contraseña 'cecom')
con permisos limitados: control de encendido/apagado de pantallas VNNOX y mensaje personalizado.
"""
import asyncio
from sqlalchemy import select
from app.database.session import SessionLocal
from app.dependencies import get_password_hash
from app.models.user import Role, User


async def create_cecom_user():
    async with SessionLocal() as db:
        # 1. Crear o actualizar rol 'cecom'
        role = (await db.execute(select(Role).where(Role.name == "cecom"))).scalar_one_or_none()
        cecom_permissions = [
            "vnnox:read",
            "vnnox:screen_status",
            "config:custom_message",
        ]
        if not role:
            role = Role(
                name="cecom",
                description="Operador CECOM: solo encendido/apagado de pantallas VNNOX y mensaje personalizado",
                permissions=cecom_permissions,
            )
            db.add(role)
            await db.flush()
            print(f"✅ Rol 'cecom' creado (id={role.id})")
        else:
            role.permissions = cecom_permissions
            print(f"ℹ️ Rol 'cecom' ya existía (id={role.id})")

        # 2. Crear o actualizar usuario 'cecom'
        user = (await db.execute(select(User).where(User.username == "cecom"))).scalar_one_or_none()
        if not user:
            user = User(
                username="cecom",
                email="cecom@puydufou.com",
                hashed_password=get_password_hash("cecom"),
                full_name="Operador CECOM",
                is_active=True,
                role_id=role.id,
            )
            db.add(user)
            await db.commit()
            print("✅ Usuario 'cecom' creado correctamente")
        else:
            user.hashed_password = get_password_hash("cecom")
            user.role_id = role.id
            user.is_active = True
            await db.commit()
            print("ℹ️ Usuario 'cecom' actualizado correctamente")


if __name__ == "__main__":
    asyncio.run(create_cecom_user())
