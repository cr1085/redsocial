# BadMen Chat - Referencia Rápida de Comandos

## Desarrollo Local

### Setup inicial
```bash
# Copiar configuración
cp app.properties.example app.properties

# Editar con tus valores
nano app.properties

# Crear volúmenes (opcional, se crean automáticamente)
mkdir -p dev-volumes/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}

# Verificar configuración
./verify-config.sh

# Iniciar
docker-compose up -d --build
```

### Comandos diarios
```bash
# Ver logs
docker-compose logs -f
docker-compose logs -f backend

# Reiniciar servicio
docker-compose restart backend

# Detener todo
docker-compose down

# Limpiar y reiniciar (BORRA DATOS!)
docker-compose down -v
```

### Acceso a servicios
```bash
# API Docs
open http://localhost:8000/docs

# Base de datos
docker-compose exec postgres psql -U badmen_user -d badmen

# Redis CLI
docker-compose exec redis redis-cli

# Shell del backend
docker-compose exec backend /bin/bash
```

---

## Producción

### Setup inicial (una sola vez)
```bash
# 1. Crear volúmenes permanentes
sudo mkdir -p /home/social/volumes/badmen/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
sudo chown -R social:social /home/social/volumes/badmen
sudo chmod -R 755 /home/social/volumes/badmen/uploads
sudo chmod 700 /home/social/volumes/badmen/{postgres-data,redis-data}

# 2. Crear directorio de configuración
sudo mkdir -p /home/social/badmen-config

# 3. Crear app.properties
sudo nano /home/social/badmen-config/app.properties
# (copiar contenido de PRODUCTION_APP_PROPERTIES.txt y editar)

# 4. Proteger archivo
sudo chmod 600 /home/social/badmen-config/app.properties
sudo chown social:social /home/social/badmen-config/app.properties
```

### Primer despliegue
```bash
cd /home/social
git clone <REPO_URL> fk-badmen-deploy
cd fk-badmen-deploy
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build
```

### Actualizar aplicación
```bash
# Método 1: Manual
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down
cd /home/social
rm -rf fk-badmen-deploy
git clone <REPO_URL> fk-badmen-deploy
cd fk-badmen-deploy
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build

# Método 2: Script automático
/home/social/badmen-redeploy.sh
```

### Monitoreo
```bash
# Ver estado
docker-compose -f docker-compose.prod.yml ps

# Ver logs
docker-compose -f docker-compose.prod.yml logs -f
docker-compose -f docker-compose.prod.yml logs -f backend
docker-compose -f docker-compose.prod.yml logs --tail=100 backend

# Ver recursos
docker stats
```

### Backup
```bash
# Base de datos
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > /home/social/backups/badmen-$(date +%Y%m%d-%H%M%S).sql

# Archivos
sudo tar -czf /home/social/backups/uploads-$(date +%Y%m%d).tar.gz /home/social/volumes/badmen/uploads/

# Todo (con servicios detenidos)
docker-compose -f docker-compose.prod.yml down
sudo tar -czf /home/social/backups/badmen-full-$(date +%Y%m%d).tar.gz /home/social/volumes/badmen/
docker-compose -f docker-compose.prod.yml up -d
```

### Restaurar
```bash
# Base de datos
docker-compose -f docker-compose.prod.yml stop backend
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U badmen_user badmen < /home/social/backups/backup.sql
docker-compose -f docker-compose.prod.yml start backend

# Archivos
docker-compose -f docker-compose.prod.yml down
sudo tar -xzf /home/social/backups/uploads-backup.tar.gz -C /
sudo chown -R social:social /home/social/volumes/badmen/uploads
docker-compose -f docker-compose.prod.yml up -d
```

---

## Generar Secretos

```bash
# SECRET_KEY (32+ caracteres)
openssl rand -hex 32

# Password fuerte
openssl rand -base64 24

# UUID
uuidgen
```

---

## Troubleshooting

### Backend no arranca
```bash
docker-compose -f docker-compose.prod.yml logs backend
cat app.properties  # Verificar configuración
```

### Error de DB
```bash
docker-compose -f docker-compose.prod.yml exec postgres pg_isready -U badmen_user
docker-compose -f docker-compose.prod.yml exec postgres psql -U badmen_user -d badmen -c "SELECT 1"
```

### Puerto ocupado
```bash
sudo lsof -i :8000
sudo kill -9 $(sudo lsof -t -i:8000)
```

### Permisos de uploads
```bash
sudo chown -R social:social /home/social/volumes/badmen/uploads
sudo chmod -R 755 /home/social/volumes/badmen/uploads
```

### Limpiar Docker
```bash
# Imágenes no usadas
docker image prune -a

# Ver uso de disco
docker system df

# Limpiar todo (CUIDADO!)
docker system prune -a --volumes
```

---

## Script de Redeployment Automático

Crear `/home/social/badmen-redeploy.sh`:

```bash
#!/bin/bash
set -e

DEPLOY_DIR="/home/social/fk-badmen-deploy"
CONFIG_DIR="/home/social/badmen-config"
REPO_URL="<URL_DEL_REPOSITORIO>"

echo "=== BadMen Chat Redeploy ==="

if [ -d "$DEPLOY_DIR" ]; then
    cd "$DEPLOY_DIR"
    docker-compose -f docker-compose.prod.yml down
    cd /home/social
    rm -rf "$DEPLOY_DIR"
fi

git clone "$REPO_URL" "$DEPLOY_DIR"
cd "$DEPLOY_DIR"
cp "$CONFIG_DIR/app.properties" .
docker-compose -f docker-compose.prod.yml up -d --build

echo "=== Deploy Complete ==="
docker-compose -f docker-compose.prod.yml ps
docker-compose -f docker-compose.prod.yml logs -f
```

Hacer ejecutable:
```bash
chmod +x /home/social/badmen-redeploy.sh
```

Usar:
```bash
/home/social/badmen-redeploy.sh
```

---

## Checklist Pre-Deploy Producción

- [ ] Volúmenes creados en `/home/social/volumes/badmen/`
- [ ] `app.properties` creado en `/home/social/badmen-config/`
- [ ] `SECRET_KEY` generada (min 32 chars)
- [ ] `DB_PASSWORD` cambiada
- [ ] `SMTP_PASS` configurada
- [ ] `ADMIN_PASSWORD` cambiada
- [ ] Permisos 600 en `app.properties`
- [ ] Permisos correctos en volúmenes
- [ ] NO commitear `app.properties`

---

## Archivos Importantes

| Archivo | Ubicación Dev | Ubicación Prod |
|---------|---------------|----------------|
| Configuración | `./app.properties` | `/home/social/badmen-config/app.properties` |
| Base de datos | `./dev-volumes/postgres-data/` | `/home/social/volumes/badmen/postgres-data/` |
| Uploads | `./dev-volumes/uploads/` | `/home/social/volumes/badmen/uploads/` |
| Redis | `./dev-volumes/redis-data/` | `/home/social/volumes/badmen/redis-data/` |

---

## URLs Útiles

- Frontend: http://localhost:8000 (dev) | https://www.weird-core.com (prod)
- API Docs: http://localhost:8000/docs
- Admin: Crear usuario con credenciales de `ADMIN_*` en app.properties

---

## Documentación Completa

- `DEPLOYMENT.md` - Guía completa de despliegue
- `PRODUCTION_SETUP.md` - Setup rápido de producción
- `VOLUMES_README.md` - Información sobre volúmenes
- `INFRASTRUCTURE_SUMMARY.md` - Resumen de la infraestructura
- `PRODUCTION_APP_PROPERTIES.txt` - Template para producción

---

**Última actualización**: 2025-12-01
