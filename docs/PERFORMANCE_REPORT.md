# Relatório de desempenho — NIA Plugin Factory

Metas do `PERFORMANCE_POLICY.md`: CPU em repouso <=1%, RAM <=150MB sem workers, startup <=3s
em ambiente preparado.

## Medição executada (2026-11-26)

Comando: `python scripts/measure_performance.py` (saída integral em `logs/performance.json`).

```json
{
  "metodo": "QApplication->primeiro processEvents em offscreen; psutil RSS e cpu_percent(1s)",
  "plataforma": "win32",
  "python": "3.15.2",
  "startup_segundos": 0.401,
  "rss_mb": 82.31,
  "cpu_repouso_percent": 0.0,
  "meta_startup_s": 3.0,
  "meta_ram_mb": 150.0,
  "meta_cpu_percent": 1.0,
  "startup_dentro_da_meta": true,
  "ram_dentro_da_meta": true,
  "cpu_dentro_da_meta": true
}
```

Interpretação honesta: são medições **reais**, mas feitas com `QT_QPA_PLATFORM=offscreen`
e sem a janela composta pelo gerenciador de janelas do Windows. Não são equivalentes a
uma sessão desktop real; para homologação definitiva é necessário repetir em GUI visível
e com workers ativos. Nenhum número foi estimado.

## Método

- Startup: `time.perf_counter()` desde a criação do `QApplication` até o primeiro
  `processEvents()` após `MainWindow.show()`.
- RAM: `psutil.Process().memory_info().rss` após 1s de repouso.
- CPU: `psutil.Process().cpu_percent(interval=1.0)` após estabilização.
- Repouso: 50 ciclos de `processEvents()` com 20ms de intervalo, sem workers.

## Medidas de arquitetura

- Watchers com debounce de 0.8s e reconciliação limitada.
- Um agente ativo por workspace; fila com leases no SQLite.
- Dashboard determinístico (zero tokens) e KPIs lidos do banco.
- Logs rotativos (2MiB x 3), redação de segredos e `QSettings` local.

## Limitações

- `psutil` está disponível no ambiente global; se ausente, `services.monitoring` devolve
  `None` com motivo explícito, nunca um número inventado.
- CPU/RAM com workers de build/clone ativos ainda não medidos.
