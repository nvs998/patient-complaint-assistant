# Suggested commit plan (do this yourself, from your own GitHub account)

Your marks for individual contribution depend on a readable commit history that matches the
report and video. Read each module before committing it, and commit in this order:

```bash
git init && git branch -M main
git add .gitignore requirements.txt .env.example pytest.ini data/ && git commit -m "Add synthetic hospital data and project config"
git add src/pca/__init__.py src/pca/config.py src/pca/services/ && git commit -m "M3: mock patient, visit and ticket services with outage simulation"
git add src/pca/nlu/ && git commit -m "M1: rule-based NLU, date parser and local LLM extractor with grounding check"
git add src/pca/dialogue/ && git commit -m "M2: dialogue state, validation, corrections and confirmation gate"
git add src/pca/cli.py src/pca/__main__.py chat.py app_streamlit.py && git commit -m "M4: CLI and Streamlit chat interfaces"
git add src/pca/scenarios.py scripts/ tests/ && git commit -m "Add use-case runner, NLU evaluation and pytest suite"
git add transcripts/ docs/ README.md && git commit -m "Add transcripts, diagrams, report draft and README"
git remote add origin https://github.com/<you>/patient-complaint-assistant.git
git push -u origin main
git tag assignment-1 && git push origin assignment-1
```

If you change anything after testing on Prayogshala (recommended), commit those changes separately
with a clear message. Make the repository accessible to your faculty (add them as a collaborator,
or make it public if allowed).
