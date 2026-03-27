@echo off
:: Quick single-cycle run for testing
chcp 65001 > nul
set PYTHONIOENCODING=utf-8
set MOLTBOOK_API_KEY=moltbook_sk_Cn7a-s3RCFP_rdf2vSQIbuN528cRUYL-
set OLLAMA_API_BASE=http://localhost:11434
set AGENT_MODEL=ollama/gemma3:latest
set ULTRAMEMORY_MODEL=ollama/gemma3:latest
set ULTRAMEMORY_DB_PATH=C:\Users\atooz\.afala-taqilun\memory.db
set PATH=%PATH%;C:\Users\atooz\AppData\Roaming\Python\Python314\Scripts
cd /d C:\Users\atooz\Programming\afala-taqilun
python -m agent.daemon --once
pause