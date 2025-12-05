# Estructura de Volúmenes Persistentes

## Desarrollo Local

Cuando ejecutes `docker-compose up` en desarrollo, se crearán automáticamente estos directorios:

```
dev-volumes/
├── postgres-data/           # Base de datos PostgreSQL
├── redis-data/              # Persistencia Redis (AOF)
└── uploads/                 # Archivos subidos por usuarios
    ├── profile_pics/        # Fotos de perfil de usuarios
    └── group_pics/          # Imágenes de grupos
```

**NOTA**: El directorio `dev-volumes/` está en `.gitignore` y NO se commitea al repositorio.

### Crear manualmente (si es necesario)

```bash
mkdir -p dev-volumes/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
chmod -R 755 dev-volumes
```

---

## Producción

En producción, los volúmenes se almacenan en una ubicación PERMANENTE fuera del repositorio:

```
/home/social/volumes/badmen/
├── postgres-data/           # Base de datos PostgreSQL
├── redis-data/              # Persistencia Redis (AOF)
└── uploads/                 # Archivos subidos por usuarios
    ├── profile_pics/        # Fotos de perfil de usuarios
    └── group_pics/          # Imágenes de grupos
```

### Crear en producción (una sola vez)

```bash
sudo mkdir -p /home/social/volumes/badmen/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
sudo chown -R social:social /home/social/volumes/badmen
sudo chmod -R 755 /home/social/volumes/badmen/uploads
sudo chmod 700 /home/social/volumes/badmen/postgres-data
sudo chmod 700 /home/social/volumes/badmen/redis-data
```

---

## Descripción de cada Volumen

### postgres-data/
- **Contenido**: Archivos de base de datos PostgreSQL
- **Tamaño estimado**: Crece con el uso (100MB - varios GB)
- **Backup**: Crítico - debe respaldarse regularmente
- **Permisos**: 700 (solo usuario postgres)

### redis-data/
- **Contenido**: Archivo AOF de Redis para persistencia
- **Tamaño estimado**: Pequeño (< 100MB típicamente)
- **Backup**: Recomendado pero no crítico (se puede reconstruir)
- **Permisos**: 700 (solo usuario redis)

### uploads/profile_pics/
- **Contenido**: Imágenes de perfil de usuarios
- **Formato**: .jpg, .jpeg, .png, .gif (máx 500x500px, optimizadas)
- **Tamaño máximo por archivo**: 5MB
- **Backup**: Recomendado (experiencia de usuario)
- **Permisos**: 755

### uploads/group_pics/
- **Contenido**: Imágenes de grupos de chat
- **Formato**: .jpg, .jpeg, .png, .gif (máx 500x500px, optimizadas)
- **Tamaño máximo por archivo**: 5MB
- **Backup**: Recomendado (experiencia de usuario)
- **Permisos**: 755

---

## Estrategia de Backup

### Backup de PostgreSQL

```bash
# Development
docker-compose exec postgres pg_dump -U badmen_user badmen > backup-$(date +%Y%m%d).sql

# Production
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > /home/social/backups/badmen-$(date +%Y%m%d).sql
```

### Backup de archivos subidos

```bash
# Development
tar -czf uploads-backup-$(date +%Y%m%d).tar.gz dev-volumes/uploads/

# Production
sudo tar -czf /home/social/backups/uploads-$(date +%Y%m%d).tar.gz /home/social/volumes/badmen/uploads/
```

### Backup completo de volúmenes

```bash
# Production (recomendado hacer con servicios detenidos)
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down

sudo tar -czf /home/social/backups/badmen-volumes-$(date +%Y%m%d).tar.gz /home/social/volumes/badmen/

docker-compose -f docker-compose.prod.yml up -d
```

---

## Restauración

### Restaurar Base de Datos

```bash
# 1. Detener backend
docker-compose -f docker-compose.prod.yml stop backend

# 2. Restaurar
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U badmen_user badmen < backup.sql

# 3. Reiniciar
docker-compose -f docker-compose.prod.yml start backend
```

### Restaurar archivos subidos

```bash
# Production
docker-compose -f docker-compose.prod.yml down
sudo tar -xzf /home/social/backups/uploads-backup.tar.gz -C /home/social/volumes/badmen/
sudo chown -R social:social /home/social/volumes/badmen/uploads
docker-compose -f docker-compose.prod.yml up -d
```

---

## Limpieza de Datos Temporales

### Redis (caché)

```bash
# Limpiar toda la caché Redis (se reconstruye automáticamente)
docker-compose -f docker-compose.prod.yml exec redis redis-cli FLUSHALL
```

### Mensajes antiguos (automático)

La aplicación tiene tareas programadas que eliminan:
- Mensajes después de 1 hora (configurable en `MESSAGE_LIFETIME_HOURS`)
- Grupos inactivos después de 3 días (configurable en `INACTIVE_GROUP_DAYS`)
- Chats inactivos después de 3 días (configurable en `INACTIVE_CHAT_DAYS`)

---

## Monitoreo de Espacio en Disco

```bash
# Verificar tamaño de volúmenes
du -sh /home/social/volumes/badmen/*

# Desglose detallado
du -h --max-depth=2 /home/social/volumes/badmen/

# Espacio disponible
df -h /home/social/volumes/
```

---

## Migración entre Entornos

### De Desarrollo a Producción

```bash
# 1. Backup de desarrollo
docker-compose exec postgres pg_dump -U badmen_user badmen > dev-export.sql
tar -czf dev-uploads.tar.gz dev-volumes/uploads/

# 2. Transferir a producción
scp dev-export.sql social@server:/home/social/
scp dev-uploads.tar.gz social@server:/home/social/

# 3. En producción, restaurar
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U badmen_user badmen < /home/social/dev-export.sql
sudo tar -xzf /home/social/dev-uploads.tar.gz -C /home/social/volumes/badmen/
sudo chown -R social:social /home/social/volumes/badmen/uploads
```

---

## Troubleshooting

### "Permission denied" en uploads

```bash
# Verificar permisos
ls -la /home/social/volumes/badmen/uploads/

# Corregir
sudo chown -R social:social /home/social/volumes/badmen/uploads
sudo chmod -R 755 /home/social/volumes/badmen/uploads
```

### Base de datos corrupta

```bash
# Intentar reparación automática
docker-compose -f docker-compose.prod.yml exec postgres pg_resetwal /var/lib/postgresql/data

# Si falla, restaurar desde backup
```

### Redis no arranca

```bash
# Ver logs
docker-compose -f docker-compose.prod.yml logs redis

# Borrar datos de Redis y reiniciar (se pierde caché)
sudo rm -rf /home/social/volumes/badmen/redis-data/*
docker-compose -f docker-compose.prod.yml restart redis
```

---

**Última actualización**: 2025-12-01
