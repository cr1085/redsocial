"""
Script para inicializar la base de datos y crear el usuario administrador global
"""
from app.core.database import SessionLocal, engine, Base
from app.models.models import User, UserRole
from app.core.security import get_password_hash
import sys


def init_database():
    """Inicializa la base de datos"""
    print("Creando tablas en la base de datos...")
    Base.metadata.create_all(bind=engine)
    print("✅ Tablas creadas")


def create_admin_user():
    """Crea el usuario administrador global si no existe"""
    db = SessionLocal()

    try:
        # Verificar si ya existe un admin
        admin = db.query(User).filter(User.role == UserRole.ADMIN).first()

        if admin:
            print("⚠️  Ya existe un usuario administrador")
            print(f"   Email: {admin.email}")
            print(f"   Nickname: {admin.nickname}")
            return

        # Crear admin
        print("\n🔧 Creando usuario administrador global...")
        email = input("Email del administrador: ").strip()
        nickname = input("Nickname del administrador: ").strip()
        password = input("Contraseña del administrador: ").strip()

        if not email or not nickname or not password:
            print("❌ Todos los campos son obligatorios")
            return

        admin = User(
            email=email,
            nickname=nickname,
            hashed_password=get_password_hash(password),
            role=UserRole.ADMIN,
            is_active=True,
            email_verified=True
        )

        db.add(admin)
        db.commit()

        print("\n✅ Usuario administrador creado exitosamente")
        print(f"   Email: {email}")
        print(f"   Nickname: {nickname}")
        print("\n⚠️  Este usuario es invisible para usuarios normales y no puede ser eliminado")

    except Exception as e:
        print(f"❌ Error creando administrador: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("BadMen Chat - Inicialización de Base de Datos")
    print("=" * 60)

    init_database()

    print("\n¿Deseas crear un usuario administrador global? (s/n): ", end="")
    choice = input().strip().lower()

    if choice == 's':
        create_admin_user()
    else:
        print("⏭️  Omitiendo creación de administrador")

    print("\n✅ Inicialización completada")
