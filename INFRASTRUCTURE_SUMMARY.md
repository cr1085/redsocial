# Resumen de Cambios de Infraestructura

## Fecha
2025-12-01

## Objetivo
Preparar BadMen Chat para despliegues en desarrollo y producción con volúmenes persistentes y configuración basada en `app.properties`.

---

## Archivos Creados

### 1. Configuración
| Archivo | Descripción | Commitear |
|---------|-------------|-----------|
| `app.properties.example` | Template de configuración SIN secretos | ✓ SÍ |
| `app.properties` | Configuración de desarrollo CON datos reales | ✗ NO |

### 2. Docker Compose
| Archivo | Descripción | Commitear |
|---------|-------------|-----------|
| `docker-compose.yml` | Ambiente de desarrollo (volúmenes locales) | ✓ SÍ |
| `docker-compose.prod.yml` | Ambiente de producción (volúmenes en /home/social) | ✓ SÍ |

### 3. Documentación
| Archivo | Descripción | Commitear |
|---------|-------------|-----------|
| `DEPLOYMENT.md` | Guía completa de despliegue | ✓ SÍ |
| `PRODUCTION_SETUP.md` | Guía rápida para producción | ✓ SÍ |
| `VOLUMES_README.md` | Documentación de volúmenes persistentes | ✓ SÍ |
| `INFRASTRUCTURE_SUMMARY.md` | Este archivo - resumen de cambios | ✓ SÍ |

### 4. Scripts
| Archivo | Descripción | Commitear |
|---------|-------------|-----------|
| `verify-config.sh` | Script de verificación pre-deploy | ✓ SÍ |

---

## Archivos Modificados

### 1. backend/app/core/config.py
**Cambios realizados:**
- Añadido soporte para leer `app.properties` (fallback a `.env`)
- Agregadas variables opcionales: `APP_ENV`, `HOST_URL`, componentes de DB individuales
- Añadida lógica para usar `HOST_URL` como alias de `FRONTEND_URL`
- Configurado `extra = "ignore"` para ignorar campos extras en properties

**Razón:** Permitir configuración flexible mediante archivo properties

### 2. .gitignore
**Cambios realizados:**
- Agregado `app.properties` (para NO commitear secretos)
- Agregado `dev-volumes/` (volúmenes de desarrollo)
- Mejorada organización con secciones comentadas
- Añadidas exclusiones adicionales (testing, backups, etc.)

**Razón:** Prevenir commit accidental de datos sensibles y volúmenes locales

---

## Estructura de Volúmenes

### Desarrollo (Local)
```
/Users/cozar/Documents/FRIKILINUX/fk-badmen/
├── dev-volumes/                    ← NO commitear (gitignore)
│   ├── postgres-data/              ← Base de datos PostgreSQL
│   ├── redis-data/                 ← Redis AOF persistence
│   └── uploads/                    ← Imágenes subidas
│       ├── profile_pics/
│       └── group_pics/
```

### Producción (Servidor)
```
/home/social/volumes/badmen/        ← PERMANENTE (nunca se borra)
├── postgres-data/                  ← Base de datos PostgreSQL
├── redis-data/                     ← Redis AOF persistence
└── uploads/                        ← Imágenes subidas
    ├── profile_pics/
    └── group_pics/

/home/social/badmen-config/         ← PERMANENTE (nunca se borra)
└── app.properties                  ← Configuración con secretos

/home/social/fk-badmen-deploy/      ← TEMPORAL (se borra en cada deploy)
└── [código de la aplicación]
```

---

## Variables de Configuración

### Variables Requeridas
- `APP_ENV` - Entorno (development/production)
- `HOST_URL` - URL principal de la aplicación
- `DATABASE_URL` - Conexión a PostgreSQL
- `REDIS_URL` - Conexión a Redis
- `SECRET_KEY` - Clave secreta para JWT (min 32 caracteres)
- `SMTP_HOST` - Servidor SMTP
- `SMTP_PORT` - Puerto SMTP
- `SMTP_USER` - Usuario SMTP
- `SMTP_PASS` - Contraseña SMTP
- `EMAIL_FROM` - Email remitente
- `EMAIL_FROM_NAME` - Nombre del remitente

### Variables Opcionales (con defaults)
- `ALGORITHM` - Algoritmo JWT (default: HS256)
- `ACCESS_TOKEN_EXPIRE_MINUTES` - Expiración token (default: 1440)
- `UPLOAD_DIR` - Directorio uploads (default: /app/uploads)
- `MAX_UPLOAD_SIZE` - Tamaño máximo upload (default: 5MB)
- `MESSAGE_LIFETIME_HOURS` - Vida de mensajes (default: 1)
- `INACTIVE_GROUP_DAYS` - Días inactividad grupo (default: 3)
- `INACTIVE_CHAT_DAYS` - Días inactividad chat (default: 3)
- `MAX_GROUPS_PER_USER` - Grupos máximos por usuario (default: 3)
- `MAX_REPORTS_BEFORE_BAN` - Reportes antes de ban (default: 5)
- `SPAM_MESSAGE_THRESHOLD` - Umbral spam (default: 3)
- `ADMIN_EMAIL` - Email admin default
- `ADMIN_NICKNAME` - Nickname admin default
- `ADMIN_PASSWORD` - Password admin default

---

## Diferencias entre Desarrollo y Producción

| Aspecto | Desarrollo | Producción |
|---------|-----------|------------|
| **Volúmenes** | `./dev-volumes/` | `/home/social/volumes/badmen/` |
| **Config** | `./app.properties` | `/home/social/badmen-config/app.properties` |
| **Hot-reload** | ✓ Sí (código montado) | ✗ No (imagen compilada) |
| **Workers** | 1 (con --reload) | 4 (optimizado) |
| **Puertos expuestos** | Todos (debugging) | Solo internos |
| **Resource limits** | Sin límites | CPU/RAM limitados |
| **Restart policy** | unless-stopped | always |
| **Security hardening** | No | Sí (no-new-privileges) |

---

## Comandos Principales

### Verificación Pre-Deploy
```bash
./verify-config.sh
```

### Desarrollo
```bash
# Iniciar
docker-compose up -d --build

# Ver logs
docker-compose logs -f

# Detener
docker-compose down
```

### Producción
```bash
# Primera vez
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build

# Actualizar
docker-compose -f docker-compose.prod.yml down
# (eliminar repositorio y reclonar)
cp /home/social/badmen-config/app.properties .
docker-compose -f docker-compose.prod.yml up -d --build
```

---

## Checklist de Seguridad

### Antes del Primer Deploy en Producción

- [ ] Crear directorios en `/home/social/volumes/badmen/`
- [ ] Crear archivo `/home/social/badmen-config/app.properties`
- [ ] Generar `SECRET_KEY` con `openssl rand -hex 32`
- [ ] Cambiar `DB_PASSWORD` a password fuerte
- [ ] Configurar credenciales SMTP correctas
- [ ] Cambiar `ADMIN_PASSWORD` (y cambiar después del primer login)
- [ ] Verificar `HOST_URL` apunta al dominio correcto
- [ ] Permisos 600 en `app.properties`
- [ ] Permisos correctos en directorios de volúmenes
- [ ] Configurar firewall si es necesario
- [ ] NO commitear `app.properties` al repositorio

---

## Flujo de Despliegue en Producción

### Primera Vez (Setup)
1. Crear estructura de volúmenes permanente
2. Crear archivo de configuración permanente
3. Configurar secretos y passwords
4. Clonar repositorio
5. Copiar configuración
6. Deploy

### Actualizaciones Subsecuentes
1. Detener contenedores
2. **ELIMINAR** repositorio completo
3. Clonar versión nueva
4. Copiar configuración (desde ubicación permanente)
5. Rebuild y redeploy
6. Datos persisten en `/home/social/volumes/badmen/`

---

## Backup y Recuperación

### Qué Respaldar

**Crítico:**
- `/home/social/volumes/badmen/postgres-data/` - Base de datos
- `/home/social/badmen-config/app.properties` - Configuración

**Recomendado:**
- `/home/social/volumes/badmen/uploads/` - Imágenes de usuarios
- `/home/social/volumes/badmen/redis-data/` - Caché (opcional)

### Comandos de Backup

```bash
# Base de datos
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > backup.sql

# Archivos subidos
tar -czf uploads-backup.tar.gz /home/social/volumes/badmen/uploads/

# Todo (con servicios detenidos)
docker-compose -f docker-compose.prod.yml down
tar -czf badmen-full-backup.tar.gz /home/social/volumes/badmen/
docker-compose -f docker-compose.prod.yml up -d
```

---

## Resolución de Problemas Comunes

### Error: "app.properties not found"
```bash
cp app.properties.example app.properties
nano app.properties  # Editar con valores reales
```

### Error: "Permission denied" en uploads
```bash
sudo chown -R social:social /home/social/volumes/badmen/uploads
sudo chmod -R 755 /home/social/volumes/badmen/uploads
```

### Error: Database connection failed
```bash
# Verificar que postgres está corriendo
docker-compose -f docker-compose.prod.yml ps postgres

# Verificar credenciales en app.properties
cat app.properties | grep DATABASE_URL
```

### Puerto 8000 ya en uso
```bash
sudo lsof -i :8000
sudo kill -9 $(sudo lsof -t -i:8000)
```

---

## Próximos Pasos Recomendados

1. **Reverse Proxy**: Configurar Nginx/Caddy delante de la aplicación
2. **SSL/TLS**: Certificados Let's Encrypt para HTTPS
3. **Monitoreo**: Implementar Prometheus + Grafana
4. **Logs**: Centralizar logs con ELK Stack o similar
5. **CI/CD**: Automatizar despliegues con GitHub Actions
6. **Backups Automáticos**: Cronjob para backups diarios
7. **Health Checks**: Monitoreo externo (UptimeRobot, etc.)

---

## Contacto

Para más información, consultar:
- `DEPLOYMENT.md` - Guía completa de despliegue
- `PRODUCTION_SETUP.md` - Guía rápida de producción
- `VOLUMES_README.md` - Documentación de volúmenes

---

**Versión**: 1.0.0
**Fecha**: 2025-12-01
**Autor**: Claude (Infrastructure Engineer)
