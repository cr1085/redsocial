#!/bin/bash

echo "=========================================="
echo "BadMen Chat - Script de Inicio"
echo "=========================================="
echo ""

# Configurar FRONTEND_URL si no está definida
if [ -z "$FRONTEND_URL" ]; then
    # Intentar detectar la IP automáticamente
    if command -v hostname &> /dev/null; then
        DETECTED_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
        if [ -n "$DETECTED_IP" ]; then
            export FRONTEND_URL="http://${DETECTED_IP}:8000"
            echo "📡 URL detectada automáticamente: $FRONTEND_URL"
        else
            export FRONTEND_URL="http://192.168.1.90:8000"
            echo "📡 Usando URL por defecto: $FRONTEND_URL"
        fi
    else
        export FRONTEND_URL="http://192.168.1.90:8000"
        echo "📡 Usando URL por defecto: $FRONTEND_URL"
    fi
    echo ""
fi

# Verificar si Docker está instalado
if ! command -v docker &> /dev/null; then
    echo "❌ Docker no está instalado. Por favor instala Docker primero."
    exit 1
fi

# Verificar si Docker Compose está instalado
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose no está instalado. Por favor instala Docker Compose primero."
    exit 1
fi

echo "✅ Docker y Docker Compose están instalados"
echo ""

# Construir imágenes
echo "📦 Construyendo imágenes de Docker..."
docker-compose build

if [ $? -ne 0 ]; then
    echo "❌ Error al construir las imágenes"
    exit 1
fi

echo "✅ Imágenes construidas exitosamente"
echo ""

# Iniciar servicios
echo "🚀 Iniciando servicios..."
docker-compose up -d

if [ $? -ne 0 ]; then
    echo "❌ Error al iniciar los servicios"
    exit 1
fi

echo "✅ Servicios iniciados"
echo ""

# Esperar a que los servicios estén listos
echo "⏳ Esperando a que los servicios estén listos..."
sleep 10

echo ""
echo "ℹ️  El usuario administrador se creará automáticamente al iniciar."
echo "   Credenciales: admin@badmen.local / admin123"

echo ""
echo "=========================================="
echo "✅ BadMen Chat está listo!"
echo "=========================================="
echo ""
echo "📱 Accede a la aplicación en: http://localhost:8000"
echo "🔌 API disponible en: http://localhost:8000/api"
echo "📊 Health check: http://localhost:8000/api/health"
echo ""
echo "Comandos útiles:"
echo "  docker-compose logs -f        # Ver logs"
echo "  docker-compose down           # Detener servicios"
echo "  docker-compose restart        # Reiniciar servicios"
echo "  make help                     # Ver todos los comandos disponibles"
echo ""
