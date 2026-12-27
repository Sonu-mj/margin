# CI-ready: `make test` is the single command any CI runs.
# (GitHub Actions workflow file pending a token with workflow scope;
#  the command below is exactly what that workflow will execute.)
.PHONY: test run
test:
	python3 -m unittest discover -s tests -v
run:
	python3 app.py
