# BadMen Chat - Guía Rápida de Producción

## Resumen Ejecutivo

Esta aplicación está configurada para despliegues idempotentes donde el repositorio se ELIMINA en cada actualización. Solo los datos en `/home/social/volumes/badmen/` persisten.

---

## 1. PREPARACIÓN INICIAL (UNA SOLA VEZ)

### Crear Estructura de Volúmenes Persistentes

```bash
# Crear directorios que NUNCA se borrarán
sudo mkdir -p /home/social/volumes/badmen/postgres-data
sudo mkdir -p /home/social/volumes/badmen/redis-data
sudo mkdir -p /home/social/volumes/badmen/uploads/profile_pics
sudo mkdir -p /home/social/volumes/badmen/uploads/group_pics

# Establecer permisos
sudo chown -R social:social /home/social/volumes/badmen
sudo chmod -R 755 /home/social/volumes/badmen/uploads
sudo chmod 700 /home/social/volumes/badmen/postgres-data
sudo chmod 700 /home/social/volumes/badmen/redis-data
```

### Crear Configuración Permanente

```bash
# Crear directorio para configuración permanente
sudo mkdir -p /home/social/badmen-config

# Crear archivo de configuración
sudo nano /home/social/badmen-config/app.properties
```

### Contenido de app.properties para Producción

```properties
# ENTORNO
APP_ENV=production

# URL PRINCIPAL
HOST_URL=https://www.weird-core.com

# BASE DE DATOS (CAMBIAR PASSWORDS!)
DB_HOST=postgres
DB_PORT=5432
DB_NAME=badmen
DB_USER=badmen_user
DB_PASSWORD=TU_PASSWORD_FUERTE_AQUI

DATABASE_URL=postgresql://badmen_user:TU_PASSWORD_FUERTE_AQUI@postgres:5432/badmen

# REDIS
REDIS_URL=redis://redis:6379/0

# SEGURIDAD (GENERAR CON: openssl rand -hex 32)
SECRET_KEY=GENERAR_CLAVE_ALEATORIA_32_CARACTERES_MINIMO

ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# EMAIL
SMTP_HOST=mail.frikilinux.com
SMTP_PORT=465
SMTP_USER=cozar@frikilinux.com
SMTP_PASS=TU_PASSWORD_SMTP_AQUI

EMAIL_FROM=cozar@frikilinux.com
EMAIL_FROM_NAME=BadMen Chat

# UPLOADS
UPLOAD_DIR=/app/uploads
MAX_UPLOAD_SIZE=5242880

# CONFIGURACIÓN DE CHAT
MESSAGE_LIFETIME_HOURS=1
INACTIVE_GROUP_DAYS=3
INACTIVE_CHAT_DAYS=3
MAX_GROUPS_PER_USER=3
MAX_REPORTS_BEFORE_BAN=5
SPAM_MESSAGE_THRESHOLD=3

# ADMIN (CAMBIAR DESPUÉS DEL PRIMER DEPLOY!)
ADMIN_EMAIL=admin@badmen.local
ADMIN_NICKNAME=admin
ADMIN_PASSWORD=CAMBIAR_PASSWORD_FUERTE
```

### Generar Secretos

```bash
# Generar SECRET_KEY
openssl rand -hex 32

# Generar password fuerte
openssl rand -base64 24
```

### Proteger el archivo de configuración

```bash
sudo chmod 600 /home/social/badmen-config/app.properties
sudo chown social:social /home/social/badmen-config/app.properties
```

---

## 2. PRIMER DESPLIEGUE

```bash
# Ir al directorio de trabajo
cd /home/social

# Clonar repositorio
git clone <URL_DEL_REPOSITORIO> fk-badmen-deploy
cd fk-badmen-deploy

# Copiar configuración desde ubicación permanente
cp /home/social/badmen-config/app.properties .

# Verificar que el archivo existe y tiene contenido
cat app.properties

# Desplegar
docker-compose -f docker-compose.prod.yml up -d --build

# Monitorear el arranque
docker-compose -f docker-compose.prod.yml logs -f

# Verificar estado (en otra terminal)
docker-compose -f docker-compose.prod.yml ps
```

---

## 3. ACTUALIZACIONES (DESPLIEGUES SUBSECUENTES)

### Proceso Manual

```bash
# 1. Detener servicios
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down

# 2. ELIMINAR repositorio
cd /home/social
rm -rf fk-badmen-deploy

# 3. Clonar versión nueva
git clone <URL_DEL_REPOSITORIO> fk-badmen-deploy
cd fk-badmen-deploy

# 4. Copiar configuración (desde ubicación permanente)
cp /home/social/badmen-config/app.properties .

# 5. Reconstruir y arrancar
docker-compose -f docker-compose.prod.yml up -d --build

# 6. Verificar
docker-compose -f docker-compose.prod.yml ps
docker-compose -f docker-compose.prod.yml logs -f backend
```

### Script Automatizado

Crear `/home/social/badmen-redeploy.sh`:

```bash
#!/bin/bash
set -e

DEPLOY_DIR="/home/social/fk-badmen-deploy"
CONFIG_DIR="/home/social/badmen-config"
REPO_URL="<URL_DE_TU_REPOSITORIO>"

echo "=== Deteniendo servicios actuales ==="
if [ -d "$DEPLOY_DIR" ]; then
    cd "$DEPLOY_DIR"
    docker-compose -f docker-compose.prod.yml down
    cd /home/social
    rm -rf "$DEPLOY_DIR"
fi

echo "=== Clonando repositorio fresco ==="
git clone "$REPO_URL" "$DEPLOY_DIR"
cd "$DEPLOY_DIR"

echo "=== Copiando configuración ==="
cp "$CONFIG_DIR/app.properties" .

echo "=== Construyendo y arrancando ==="
docker-compose -f docker-compose.prod.yml up -d --build

echo "=== Estado del despliegue ==="
docker-compose -f docker-compose.prod.yml ps

echo "=== Logs (Ctrl+C para salir) ==="
docker-compose -f docker-compose.prod.yml logs -f
```

Hacerlo ejecutable y usar:

```bash
chmod +x /home/social/badmen-redeploy.sh
/home/social/badmen-redeploy.sh
```

---

## 4. ESTRUCTURA DE ARCHIVOS EN PRODUCCIÓN

```
/home/social/
├── volumes/badmen/              ← PERMANENTE (NUNCA SE BORRA)
│   ├── postgres-data/           ← Base de datos
│   ├── redis-data/              ← Caché Redis
│   └── uploads/                 ← Imágenes subidas
│       ├── profile_pics/        ← Fotos de perfil
│       └── group_pics/          ← Fotos de grupos
│
├── badmen-config/               ← PERMANENTE (NUNCA SE BORRA)
│   └── app.properties           ← Configuración con secretos
│
└── fk-badmen-deploy/            ← TEMPORAL (SE BORRA EN CADA DEPLOY)
    ├── backend/                 ← Código aplicación
    ├── frontend/                ← Archivos estáticos
    ├── docker-compose.prod.yml  ← Configuración Docker
    └── app.properties           ← Copia desde badmen-config/
```

---

## 5. COMANDOS ÚTILES

### Verificar Estado

```bash
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml ps
```

### Ver Logs

```bash
# Todos los servicios
docker-compose -f docker-compose.prod.yml logs -f

# Solo backend
docker-compose -f docker-compose.prod.yml logs -f backend

# Últimas 100 líneas
docker-compose -f docker-compose.prod.yml logs --tail=100 backend
```

### Reiniciar un Servicio

```bash
docker-compose -f docker-compose.prod.yml restart backend
```

### Backup de Base de Datos

```bash
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > /home/social/backups/badmen-$(date +%Y%m%d-%H%M%S).sql
```

### Restaurar Base de Datos

```bash
# Detener backend
docker-compose -f docker-compose.prod.yml stop backend

# Restaurar
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U badmen_user badmen < /home/social/backups/backup.sql

# Reiniciar backend
docker-compose -f docker-compose.prod.yml start backend
```

### Acceder a la Base de Datos

```bash
docker-compose -f docker-compose.prod.yml exec postgres psql -U badmen_user -d badmen
```

### Acceder a Redis CLI

```bash
docker-compose -f docker-compose.prod.yml exec redis redis-cli
```

### Limpiar Docker

```bash
# Eliminar imágenes no usadas
docker image prune -a

# Ver uso de disco
docker system df
```

---

## 6. SOLUCIÓN DE PROBLEMAS

### El backend no arranca

```bash
# Ver logs detallados
docker-compose -f docker-compose.prod.yml logs backend

# Verificar que app.properties existe
ls -la app.properties

# Verificar configuración
cat app.properties
```

### Error de conexión a base de datos

```bash
# Verificar que postgres está corriendo
docker-compose -f docker-compose.prod.yml ps postgres

# Probar conexión
docker-compose -f docker-compose.prod.yml exec postgres pg_isready -U badmen_user
```

### Problemas con subida de archivos

```bash
# Verificar permisos del volumen
ls -la /home/social/volumes/badmen/uploads/

# Verificar mount en contenedor
docker-compose -f docker-compose.prod.yml exec backend ls -la /app/uploads
```

### Puerto 8000 en uso

```bash
# Ver qué usa el puerto
sudo lsof -i :8000

# Matar proceso
sudo kill -9 $(sudo lsof -t -i:8000)
```

---

## 7. CHECKLIST DE SEGURIDAD

Antes del primer deploy, verificar:

- [ ] `DB_PASSWORD` cambiada a password fuerte
- [ ] `SECRET_KEY` generada con `openssl rand -hex 32`
- [ ] `SMTP_PASS` configurada correctamente
- [ ] `ADMIN_PASSWORD` cambiada (cambiar después del primer login)
- [ ] `HOST_URL` apunta al dominio correcto
- [ ] Archivo `app.properties` tiene permisos 600
- [ ] Directorios en `/home/social/volumes/badmen/` creados
- [ ] Firewall configurado (si aplica)

---

## 8. RESUMEN DE UBICACIONES CRÍTICAS

| ¿Qué? | ¿Dónde? | ¿Persiste? |
|-------|---------|------------|
| Base de datos | `/home/social/volumes/badmen/postgres-data/` | SÍ ✓ |
| Redis data | `/home/social/volumes/badmen/redis-data/` | SÍ ✓ |
| Imágenes subidas | `/home/social/volumes/badmen/uploads/` | SÍ ✓ |
| Configuración | `/home/social/badmen-config/app.properties` | SÍ ✓ |
| Código | `/home/social/fk-badmen-deploy/` | NO ✗ |

---

## 9. CONTACTO Y SOPORTE

Para más detalles, consultar: **DEPLOYMENT.md**

---

**Fecha**: 2025-12-01
**Versión**: 1.0.0
