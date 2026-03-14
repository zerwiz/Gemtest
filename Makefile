# Gemtest – quick commands (optional)
# Usage: make install | setup | run-api | run-dashboard

.PHONY: install setup run-api run-dashboard stop

install:
	./install.sh

setup: install

run-api:
	cd systems/social-content-service && ./.venv/bin/python -m uvicorn api:app --host 0.0.0.0 --port 5000

run-dashboard:
	./start.sh

stop:
	./stop.sh
