.PHONY: ajuda subir derrubar logs migrar nova-migracao testes lint formatar semear

ajuda:
	@echo "subir           - sobe mysql, api e web (docker compose)"
	@echo "derrubar        - derruba os servicos"
	@echo "logs            - acompanha os logs da api"
	@echo "migrar          - aplica as migracoes do banco"
	@echo "nova-migracao   - cria uma migracao: make nova-migracao m='texto'"
	@echo "semear          - cria a escola e os usuarios ficticios de desenvolvimento"
	@echo "testes          - roda os testes da api e do web"
	@echo "lint            - confere formatacao e lint"

subir:
	docker compose up --build

derrubar:
	docker compose down

logs:
	docker compose logs -f api

migrar:
	docker compose exec api alembic upgrade head

nova-migracao:
	docker compose exec api alembic revision --autogenerate -m "$(m)"

semear:
	docker compose exec api python -m app.semear

testes:
	cd apps/api && pytest -q
	cd apps/web && npm test

lint:
	cd apps/api && ruff check . && ruff format --check .
	cd apps/web && npm run lint
