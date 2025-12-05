# BadMen Chat

Sistema de chat en tiempo real con interfaz estilo Windows 95, construido con FastAPI, PostgreSQL, Redis y WebSockets.

## Características

### Autenticación y Seguridad
- Registro de usuarios con email único y nickname único
- Confirmación de email obligatoria antes de usar el sistema
- Recuperación de contraseña por email
- Actualización de perfil (email, nickname, contraseña)
- Sistema de tokens JWT para autenticación segura
- Contraseñas hasheadas con bcrypt

### Gestión de Usuarios
- Búsqueda de usuarios por nickname o email
- Ver perfil público de usuarios
- Foto de perfil personalizable (PNG, JPG, GIF)
- Estado online/offline en tiempo real
- Sistema de reportes (5 reportes = ban automático)
- Contador de mensajes no leídos por chat

### Sistema de Amistades
- Enviar/aceptar/rechazar solicitudes de amistad
- Ver lista de amigos
- Bloqueo bidireccional de usuarios
- Los bloqueos son reversibles

### Chats Privados
- Mensajería en tiempo real vía WebSockets
- Los chats entre amigos se conservan aunque estén vacíos
- Los chats con no-amigos se eliminan automáticamente a los 3 días sin actividad
- Los mensajes se borran automáticamente 1 hora después de enviarse
- Historial de mensajes mientras no expiren
- Indicador de usuarios conectados
- Envío de imágenes en mensajes (PNG, JPG, GIF)
- Contador de mensajes no leídos en tiempo real

### Grupos
- Crear hasta 3 grupos por usuario
- Agregar amigos directamente al grupo
- Solicitudes para unirse a grupos (requieren aprobación del admin)
- Administración de miembros
- Foto de perfil de grupo personalizable
- Los grupos inactivos por más de 3 días se eliminan automáticamente
- Sistema de reportes para grupos (5 reportes = eliminación)
- Envío de imágenes en mensajes de grupo
- Contador de mensajes no leídos por grupo
- Contador de miembros en tiempo real

### Anti-Spam
- Detección automática: 3 mensajes idénticos = ban inmediato
- El usuario baneado por spam no puede volver a registrarse

### Administrador Global
- Invisible para usuarios normales
- Ver listado completo de usuarios y grupos
- Eliminar usuarios (se borran sus grupos y se banean sus credenciales)
- Eliminar grupos
- Protección especial (no puede ser reportado ni eliminado)

### Limpieza Automática
- Mensajes expirados (1 hora después de enviarse)
- Grupos inactivos (3 días sin actividad)
- Chats inactivos con no-amigos (3 días sin actividad)
- Logs de spam antiguos
- Ejecuta automáticamente cada hora

## Tecnologías

### Backend
- **FastAPI**: Framework web moderno y rápido
- **PostgreSQL**: Base de datos relacional
- **Redis**: Caché y tareas en background
- **SQLAlchemy**: ORM para Python
- **WebSockets**: Mensajería en tiempo real
- **APScheduler**: Tareas periódicas
- **Pydantic**: Validación de datos

### Frontend
- **HTML/CSS/JavaScript**: Vanilla (sin frameworks)
- **Estilo Windows 95**: Interfaz retro funcional

### DevOps
- **Docker**: Containerización
- **Docker Compose**: Orquestación de servicios

## Instalación

### Requisitos Previos
- Docker
- Docker Compose

### Pasos

1. **Clonar el repositorio**
```bash
git clone <repository-url>
cd fk-badmen
```

2. **Configurar app.properties**

La aplicación usa `app.properties` para la configuración. Nunca commitees este archivo:

```bash
# Copiar el template de ejemplo
cp app.properties.example app.properties

# Editar con tus valores
nano app.properties
```

Valores que DEBES cambiar:
- `SECRET_KEY`: Genera uno con `openssl rand -hex 32`
- `DB_PASSWORD`: Usa una contraseña segura
- `SMTP_*`: Configura tus credenciales de email
- `HOST_URL`: Tu URL (desarrollo: `http://localhost:8000`, producción: tu dominio)

3. **Construir y ejecutar con Docker**
```bash
docker-compose up --build
```

Esto iniciará:
- PostgreSQL en puerto 5432 (datos persistentes en `./dev-volumes/postgres-data/`)
- Redis en puerto 6379 (datos persistentes en `./dev-volumes/redis-data/`)
- Backend (FastAPI) en puerto 8000
- **El administrador se crea automáticamente al iniciar**

4. **Acceder a la aplicación**

Abre tu navegador en: `http://localhost:8000`

**Credenciales de administrador por defecto:**
- Email: `admin@badmen.local` (configurable en `app.properties`)
- Nickname: `admin`
- Password: `admin123` (configurable en `app.properties`)

**NOTA**: Los datos ahora son persistentes y se almacenan en `./dev-volumes/`. Para limpiar todo, usa `docker-compose down -v` y elimina el directorio `dev-volumes`.

## Uso

### Para Usuarios Normales

1. **Registro**
   - Accede a `http://localhost:8000`
   - Haz clic en "Registrarse"
   - Ingresa email, nickname y contraseña
   - Verifica tu email haciendo clic en el enlace recibido

2. **Iniciar Sesión**
   - Ingresa tu email y contraseña
   - Haz clic en "Iniciar Sesión"

3. **Buscar Usuarios**
   - Haz clic en "Buscar Usuarios"
   - Escribe el nickname del usuario
   - Haz clic en "Chat" para iniciar conversación

4. **Enviar Mensajes**
   - Selecciona un chat de la lista
   - Escribe tu mensaje en la caja de texto
   - Presiona Enter o haz clic en "Enviar"

5. **Crear Grupos**
   - Haz clic en "Grupos"
   - Haz clic en "Crear Grupo"
   - Ingresa nombre y descripción
   - Agrega amigos o espera solicitudes

6. **Unirse a Grupos**
   - Haz clic en "Grupos" > "Explorar Grupos"
   - Haz clic en "Unirse" en el grupo deseado
   - Espera aprobación del administrador

### Para Administrador Global

**Credenciales por defecto:**
- Email: `admin@badmen.local`
- Password: `admin123`

1. **Iniciar Sesión**
   - Usa las credenciales por defecto mencionadas arriba

2. **Ver Usuarios**
   - Accede a la API: `GET /api/users/`
   - O usa herramientas como Postman, curl, etc.

3. **Eliminar Usuario**
   - `DELETE /api/users/{user_id}`
   - Esto baneará el email y nickname

4. **Ver Grupos**
   - `GET /api/groups/admin/all`

5. **Eliminar Grupo**
   - `DELETE /api/groups/admin/{group_id}`

**Cambiar credenciales del admin:**
Edita el archivo `app.properties`:
```properties
ADMIN_EMAIL=tu-email@ejemplo.com
ADMIN_NICKNAME=tu-nickname
ADMIN_PASSWORD=tu-password-seguro
```

Luego reinicia el contenedor backend:
```bash
docker-compose restart backend
```

## API Endpoints

### Autenticación
- `POST /api/auth/register` - Registrar usuario
- `POST /api/auth/login` - Iniciar sesión
- `GET /api/auth/verify-email?token=<token>` - Verificar email
- `POST /api/auth/forgot-password` - Solicitar recuperación de contraseña
- `POST /api/auth/reset-password` - Restablecer contraseña

### Usuarios
- `GET /api/users/me` - Obtener perfil propio
- `PUT /api/users/me` - Actualizar perfil
- `POST /api/users/me/profile-picture` - Subir foto de perfil
- `GET /api/users/search?query=<query>` - Buscar usuarios
- `POST /api/users/{user_id}/report` - Reportar usuario
- `DELETE /api/users/{user_id}/report` - Quitar reporte

### Amigos
- `POST /api/friends/{user_id}` - Enviar solicitud de amistad
- `POST /api/friends/{user_id}/accept` - Aceptar solicitud
- `DELETE /api/friends/{user_id}` - Eliminar amistad
- `GET /api/friends/` - Listar amigos
- `GET /api/friends/requests` - Listar solicitudes pendientes
- `POST /api/friends/block/{user_id}` - Bloquear usuario
- `DELETE /api/friends/block/{user_id}` - Desbloquear usuario
- `GET /api/friends/blocked` - Listar bloqueados

### Chats
- `GET /api/chats/` - Listar chats
- `POST /api/chats/{user_id}` - Crear/obtener chat con usuario
- `GET /api/chats/{chat_id}/messages` - Obtener mensajes de chat
- `DELETE /api/chats/{chat_id}` - Eliminar chat (solo no-amigos)

### Grupos
- `POST /api/groups/` - Crear grupo
- `GET /api/groups/` - Listar todos los grupos
- `GET /api/groups/my-groups` - Listar mis grupos
- `GET /api/groups/{group_id}` - Obtener información de grupo
- `PUT /api/groups/{group_id}` - Actualizar grupo (admin)
- `POST /api/groups/{group_id}/profile-picture` - Subir foto de grupo (admin)
- `DELETE /api/groups/{group_id}` - Eliminar grupo (admin)
- `POST /api/groups/{group_id}/join-request` - Solicitar unirse
- `GET /api/groups/{group_id}/join-requests` - Ver solicitudes (admin)
- `POST /api/groups/{group_id}/accept-join/{user_id}` - Aceptar solicitud (admin)
- `POST /api/groups/{group_id}/add-member/{user_id}` - Agregar amigo (admin)
- `DELETE /api/groups/{group_id}/members/{user_id}` - Eliminar miembro/salir
- `POST /api/groups/{group_id}/report` - Reportar grupo
- `DELETE /api/groups/{group_id}/report` - Quitar reporte

### WebSocket
- `WS /ws?token=<jwt_token>` - Conectar a WebSocket para mensajería en tiempo real

## Estructura del Proyecto

```
fk-badmen/
├── backend/
│   ├── app/
│   │   ├── api/           # Endpoints de la API
│   │   ├── core/          # Configuración, seguridad, DB
│   │   ├── models/        # Modelos SQLAlchemy
│   │   ├── schemas/       # Esquemas Pydantic
│   │   ├── services/      # Lógica de negocio
│   │   ├── tasks/         # Tareas periódicas
│   │   ├── utils/         # Utilidades
│   │   └── main.py        # Punto de entrada
│   ├── alembic/           # Migraciones de base de datos
│   ├── Dockerfile
│   ├── requirements.txt
│   └── init_db.py         # Script de inicialización
├── frontend/
│   ├── static/
│   │   ├── css/           # Estilos Windows 95
│   │   ├── js/            # JavaScript
│   │   └── images/        # Imágenes
│   └── templates/
│       └── index.html     # HTML principal
├── dev-volumes/           # Volúmenes de desarrollo (NO en git)
│   ├── postgres-data/     # Base de datos PostgreSQL
│   ├── redis-data/        # Datos Redis
│   └── uploads/           # Archivos subidos
│       ├── profile_pics/  # Fotos de perfil
│       └── group_pics/    # Fotos de grupos
├── docker-compose.yml     # Configuración para desarrollo
├── docker-compose.prod.yml # Configuración para producción
├── app.properties.example # Template de configuración (en git)
├── app.properties         # Configuración real (NO en git)
├── DEPLOYMENT.md          # Guía completa de despliegue
├── PRODUCTION_SETUP.md    # Guía rápida de producción
├── QUICK_REFERENCE.md     # Comandos de referencia rápida
├── VOLUMES_README.md      # Información sobre volúmenes
└── README.md              # Este archivo
```

## Reglas de Negocio

### Mensajes
- Se borran automáticamente 1 hora después de enviarse
- Se detecta spam: 3 mensajes idénticos = ban automático
- Solo se pueden enviar entre usuarios no bloqueados

### Chats Privados
- Entre amigos: se conservan aunque estén vacíos
- Entre no-amigos: se eliminan a los 3 días sin actividad
- Se pueden enviar mensajes sin ser amigos

### Grupos
- Máximo 3 grupos por usuario
- Se eliminan automáticamente a los 3 días sin actividad
- Solo el admin puede agregar/eliminar miembros
- Solo se pueden agregar amigos directamente

### Reportes
- 1 reporte por usuario
- Reversibles mientras no se alcance el límite
- 5 reportes = eliminación automática y ban

### Bans
- Email y nickname quedan permanentemente baneados
- No pueden volver a registrarse
- Se borran todos los datos excepto las credenciales baneadas

## Configuración

### Sistema de Configuración app.properties

BadMen Chat usa un sistema de configuración basado en archivos `.properties` para separar código de configuración:

**Archivos de configuración:**
- `app.properties.example`: Template committeable al repositorio con valores de ejemplo
- `app.properties`: Archivo real con datos sensibles (NO commiteado, en `.gitignore`)

**Variables críticas:**

| Variable | Descripción | Ejemplo |
|----------|-------------|---------|
| `APP_ENV` | Entorno de ejecución | `development` o `production` |
| `HOST_URL` | URL principal de la app | `http://localhost:8000` o `https://www.weird-core.com` |
| `SECRET_KEY` | Clave secreta para JWT (32+ chars) | Generar con `openssl rand -hex 32` |
| `DB_PASSWORD` | Contraseña de PostgreSQL | Contraseña segura |
| `DATABASE_URL` | URL completa de conexión a DB | `postgresql://user:pass@postgres:5432/badmen` |
| `SMTP_HOST` | Servidor SMTP para emails | `mail.frikilinux.com` |
| `SMTP_PORT` | Puerto SMTP | `465` (SSL) o `587` (TLS) |
| `SMTP_USER` | Usuario SMTP | `noreply@example.com` |
| `SMTP_PASS` | Contraseña SMTP | Contraseña del email |
| `ADMIN_EMAIL` | Email del administrador | `admin@badmen.local` |
| `ADMIN_PASSWORD` | Contraseña del admin | `admin123` (cambiar en producción) |

**Configuración inicial:**
```bash
# 1. Copiar template
cp app.properties.example app.properties

# 2. Generar SECRET_KEY seguro
openssl rand -hex 32

# 3. Editar app.properties con los valores reales
nano app.properties

# 4. Iniciar aplicación
docker-compose up --build
```

**IMPORTANTE:** Nunca commitees `app.properties` al repositorio. Está incluido en `.gitignore`.

### Diferencias Desarrollo vs Producción

| Aspecto | Desarrollo | Producción |
|---------|-----------|------------|
| **Compose file** | `docker-compose.yml` | `docker-compose.prod.yml` |
| **HOST_URL** | `http://localhost:8000` | `https://www.weird-core.com` |
| **Volúmenes** | `./dev-volumes/` | `/home/social/volumes/badmen/` |
| **Contenedores** | `badmenpostgresdev`, `badmenredisdev`, `badmenbackenddev` | `badmenpostgresprod`, `badmenredisprod`, `badmenbackendprod` |
| **SSL/HTTPS** | No (HTTP directo) | Nginx reverse proxy maneja SSL |
| **Puerto expuesto** | 8000 | 8000 (interno, Nginx hace proxy) |
| **app.properties** | En directorio del repo | Copiado desde `/home/social/badmen-config/` |

## Volúmenes Persistentes

**Los datos YA NO son volátiles**. Todos los datos persisten entre reinicios:

### Desarrollo
Los volúmenes se almacenan en `./dev-volumes/` (ignorado en git):

```
dev-volumes/
├── postgres-data/     # Base de datos PostgreSQL
├── redis-data/        # Persistencia Redis
└── uploads/           # Archivos subidos
    ├── profile_pics/  # Fotos de perfil
    └── group_pics/    # Fotos de grupos
```

**Limpiar datos de desarrollo:**
```bash
docker-compose down -v
rm -rf dev-volumes
```

### Producción
Los volúmenes se almacenan en `/home/social/volumes/badmen/` (ubicación permanente):

```
/home/social/volumes/badmen/
├── postgres-data/     # Base de datos PostgreSQL
├── redis-data/        # Persistencia Redis
└── uploads/           # Archivos subidos
    ├── profile_pics/  # Fotos de perfil
    └── group_pics/    # Fotos de grupos
```

**IMPORTANTE:** En producción, el repositorio se ELIMINA en cada deploy. Solo los datos en `/home/social/volumes/badmen/` persisten. Ver `DEPLOYMENT.md` para más información.

**Backup de volúmenes:**
```bash
# Desarrollo
tar -czf backup-dev-$(date +%Y%m%d).tar.gz dev-volumes/

# Producción
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > /home/social/backups/badmen-$(date +%Y%m%d).sql
```

## Despliegue en Producción

### Resumen Rápido

BadMen Chat está diseñado para despliegues idempotentes donde el repositorio se elimina en cada actualización. Solo los datos en volúmenes persisten.

**Configuración de Producción:**
- **Host:** https://www.weird-core.com
- **Puerto interno:** 8000
- **SSL/HTTPS:** Manejado por Nginx reverse proxy
- **Volúmenes:** `/home/social/volumes/badmen/`
- **Configuración:** `/home/social/badmen-config/app.properties`

**Nombres de contenedores:**
- `badmenpostgresprod`
- `badmenredisprod`
- `badmenbackendprod`

### Setup Inicial (Una Sola Vez)

1. **Crear volúmenes permanentes:**
```bash
sudo mkdir -p /home/social/volumes/badmen/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
sudo chown -R social:social /home/social/volumes/badmen
sudo chmod -R 755 /home/social/volumes/badmen/uploads
sudo chmod 700 /home/social/volumes/badmen/{postgres-data,redis-data}
```

2. **Crear configuración permanente:**
```bash
sudo mkdir -p /home/social/badmen-config
sudo nano /home/social/badmen-config/app.properties
# (copiar valores de app.properties.example y configurar para producción)
sudo chmod 600 /home/social/badmen-config/app.properties
```

3. **Primer despliegue:**
```bash
cd /home/social
git clone <repository-url> fk-badmen-deploy
cd fk-badmen-deploy
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build
```

### Actualización (Despliegues Subsecuentes)

```bash
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down
cd /home/social
rm -rf fk-badmen-deploy
git clone <repository-url> fk-badmen-deploy
cd fk-badmen-deploy
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build
```

**Ver guías completas:**
- `PRODUCTION_SETUP.md`: Guía rápida de producción
- `DEPLOYMENT.md`: Guía completa de despliegue con troubleshooting
- `QUICK_REFERENCE.md`: Comandos de referencia rápida

## Solución de Problemas

### Error de conexión a la base de datos
```bash
# Desarrollo
docker-compose restart postgres backend

# Producción
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml restart postgres backend
```

### Backend no arranca
```bash
# Verificar logs
docker-compose logs backend

# Verificar que app.properties existe
ls -la app.properties

# Verificar configuración
cat app.properties
```

### Reiniciar todo limpio (BORRA DATOS!)
```bash
# Desarrollo
docker-compose down -v
rm -rf dev-volumes
docker-compose up --build

# Producción (PELIGRO - solo con backup!)
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down -v
sudo rm -rf /home/social/volumes/badmen/*
# Recrear estructura y redesplegar
```

### Problemas con subida de archivos
```bash
# Verificar permisos de volúmenes
ls -la dev-volumes/uploads/  # Desarrollo
ls -la /home/social/volumes/badmen/uploads/  # Producción

# Corregir permisos (desarrollo)
chmod -R 755 dev-volumes/uploads

# Corregir permisos (producción)
sudo chown -R social:social /home/social/volumes/badmen/uploads
sudo chmod -R 755 /home/social/volumes/badmen/uploads
```

### Comandos de contenedor específicos
```bash
# Desarrollo
docker-compose exec badmenbackenddev /bin/bash
docker-compose logs -f badmenbackenddev

# Producción
docker-compose -f docker-compose.prod.yml exec badmenbackendprod /bin/bash
docker-compose -f docker-compose.prod.yml logs -f badmenbackendprod
```

## Seguridad

### Implementado
- Las contraseñas se almacenan hasheadas con bcrypt
- Los tokens JWT tienen expiración de 24 horas (configurable en `app.properties`)
- Las APIs validan permisos y propiedad de recursos
- Las imágenes se validan y redimensionan automáticamente (máx 500x500px, 5MB)
- Se previene inyección SQL mediante ORM (SQLAlchemy)
- CORS configurado (ajustar en producción)
- Archivo `app.properties` con datos sensibles no se commitea (en `.gitignore`)
- Validación de formatos de archivo para uploads
- Sistema anti-spam con ban automático

### Recomendaciones para Producción
- Cambiar `SECRET_KEY`: Generar con `openssl rand -hex 32`
- Cambiar `DB_PASSWORD`: Usar contraseña fuerte y única
- Cambiar `ADMIN_PASSWORD`: Cambiar inmediatamente después del primer login
- Usar HTTPS: Configurar Nginx reverse proxy con certificado SSL
- Configurar firewall: Permitir solo puertos necesarios (80, 443, 22)
- Backups regulares: Base de datos y volumen de uploads
- Monitoreo: Revisar logs periódicamente
- Actualizar: Mantener Docker y dependencias actualizadas
- Rotar credenciales SMTP periódicamente

## Documentación Adicional

Este README proporciona una visión general. Para información detallada, consulta:

- **DEPLOYMENT.md**: Guía completa de despliegue con todos los detalles técnicos, troubleshooting y mejores prácticas
- **PRODUCTION_SETUP.md**: Guía rápida y práctica para despliegue en producción
- **QUICK_REFERENCE.md**: Comandos de referencia rápida para operaciones comunes
- **VOLUMES_README.md**: Información detallada sobre volúmenes, backups y restauración
- **app.properties.example**: Template de configuración con todas las variables disponibles

## Licencia

Este proyecto es de uso educativo y para pruebas.

## Contribuciones

Para reportar bugs o sugerir mejoras, abre un issue en el repositorio.
