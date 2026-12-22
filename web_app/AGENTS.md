# Regras do Workspace (`web_app`) — Windows + Antigravity CLI (`agy`)

## Inicialização e reinício do servidor FastAPI (`localhost:8000`)

No Windows, executar `python app.py` ou `uvicorn --reload` diretamente preso ao console do `agy` (ou encerrar tarefas em segundo plano via sinais de console como `CTRL_C_EVENT` / `CTRL_BREAK_EVENT` / `taskkill` sem `/F`) derruba o próprio `agy.exe` com o erro `CLI error: program was killed: program was interrupted`.

Para evitar esse problema:

1. **NUNCA** execute `python app.py` nem `uvicorn` diretamente como tarefa em segundo plano (`IsDaemon: true`) dentro da sessão do `agy`.
2. **NUNCA** reative `reload=True` como padrão em `app.py` (mantenha controlado por `UVICORN_RELOAD=1`).
3. **NUNCA** use `taskkill` sem `/F` nem `manage_task` para matar o servidor no console compartilhado.
4. Para **iniciar ou reiniciar** o servidor em `http://127.0.0.1:8000`, execute **SEMPRE** o script isolado (com `BypassSandbox: true`):
   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\iniciar_servidor.ps1
   ```
   Esse script encerra a porta `8000` com `Stop-Process -Force` (sem `CTRL_C_EVENT`), inicia `python app.py` em um console oculto completamente isolado do `agy`, grava logs em `server.log` / `server.err.log` e valida `http://127.0.0.1:8000/` antes de retornar.
