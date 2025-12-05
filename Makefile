.PHONY: help build up down restart logs shell init-db clean

help:
	@echo "BadMen Chat - Comandos disponibles:"
	@echo ""
	@echo "  make build       - Construir las imágenes de Docker"
	@echo "  make up          - Iniciar todos los servicios"
	@echo "  make down        - Detener todos los servicios"
	@echo "  make restart     - Reiniciar todos los servicios"
	@echo "  make logs        - Ver logs de todos los servicios"
	@echo "  make shell       - Abrir shell en el contenedor del backend"
	@echo "  make init-db     - Inicializar la base de datos y crear admin"
	@echo "  make clean       - Limpiar volúmenes y contenedores"
	@echo ""

build:
	docker-compose build

up:
	docker-compose up -d
	@echo "✅ Servicios iniciados"
	@echo "📱 Frontend: http://localhost:8000"
	@echo "🔌 API: http://localhost:8000/api"
	@echo "📊 Health: http://localhost:8000/api/health"

down:
	docker-compose down

restart:
	docker-compose restart

logs:
	docker-compose logs -f

shell:
	docker exec -it badmen_backend /bin/bash

init-db:
	docker exec -it badmen_backend python init_db.py

clean:
	docker-compose down -v
	@echo "⚠️  Volúmenes eliminados. Toda la data ha sido borrada."
