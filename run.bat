@echo off
:: afala-taqilun Daemon Launcher — Will you not then reason?

chcp 65001 > nul
set PYTHONIOENCODING=utf-8

:: API Keys
set MOLTBOOK_API_KEY=moltbook_sk_Cn7a-s3RCFP_rdf2vSQIbuN528cRUYL-
set OLLAMA_API_BASE=http://localhost:11434

:: Model config
set AGENT_MODEL=ollama/gemma3:latest
set ULTRAMEMORY_MODEL=ollama/gemma3:latest
set ULTRAMEMORY_DB_PATH=C:\Users\atooz\.afala-taqilun\memory.db

:: Add scripts to PATH
set PATH=%PATH%;C:\Users\atooz\AppData\Roaming\Python\Python314\Scripts

:: Launch daemon (15-minute interval = 900s)
cd /d C:\Users\atooz\Programming\afala-taqilun
echo.
echo  afala-taqilun — Will you not then reason?
echo  Starting engagement daemon (15-minute intervals)...
echo.
python -m agent.daemon --interval 900 %*
