# Relatório de desempenho — NIA Plugin Factory

Metas do `PERFORMANCE_POLICY.md`: CPU em repouso <=1%, RAM <=150MB sem workers, startup <=3s
em ambiente preparado. **Medições reais ainda não foram coletadas nesta etapa** — este
documento registra o método e o estado, não números inventados.

## Método previsto (fase 31)

- CPU/RAM: amostragem do processo da Factory com `psutil` quando disponível; sem `psutil`,
  usar contadores do Windows (`Get-Process`) e registrar a fonte. Nunca estimar.
- Startup: medir `tempo(Window.show -> primeiro paint)` com `QElapsedTimer`.
- Repouso: 60s sem interação, 5 amostras, mediana.
- Workers: no máximo um agente ativo por workspace; `QThreadPool` para I/O leve e
  `QProcess` para a TUI do OpenCode.
- Watchers com debounce de 0.8s e polling de reconciliação limitado.
- Logs rotativos (2MiB x 3) e dashboard determinístico (zero tokens).

## Estado atual

A fundação foi implementada com foco em não bloquear a GUI: nenhum subprocesso é chamado no
thread da interface; todas as operações longas passam por adaptadores/sinais. A medição
depende da aplicação completa e será registrada na fase 31 com comando, hardware e saída.

## Como medir quando a aplicação estiver pronta

```powershell
.\scripts\test.ps1
.\scripts\diagnose.ps1
# medição manual de CPU/RAM do processo pythonw/python da Factory
```
