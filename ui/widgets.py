# -*- coding: utf-8 -*-
"""Componentes Qt reutilizáveis da NIA Plugin Factory.

Regra: nenhum widget faz I/O. Eles apenas expõem sinais que o ctx/consumidor
conecta (carregamento, cancelamento, confirmação).
"""
from __future__ import annotations

from typing import Iterable

from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

__all__ = [
    "StatCard", "ProgressStep", "StatusChip", "EmptyState", "ErrorState",
    "LoadingState", "TableView", "StateStack", "CollapsibleSidebar", "HeaderBar",
    "make_button",
]

# Grid de 4px /alturas do DESIGN_SYSTEM.md
ESPACO = 8
MARGEM = 24
ALTURA_BOTAO = 36
LARGURA_SIDEBAR = 224
LARGURA_RECOLHIDA = 64
ALTURA_TOPO = 56
ALTURA_LINHA = 40

_ESTADOS = {
    "pendente": ("○", "info"),
    "ativo": ("◐", "info"),
    "concluido": ("✓", "sucesso"),
    "erro": ("!", "erro"),
    "ignorado": ("–", "neutro"),
}

_TONS = {
    "neutro": ("•", "neutro"),
    "info": ("◉", "info"),
    "sucesso": ("✓", "sucesso"),
    "aviso": ("!", "aviso"),
    "erro": ("×", "erro"),
}


def _polir(widget: QWidget) -> None:
    """Força reavaliação de QSS após mudar propriedades dinâmicas."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def _rotulo(texto: str, classe: str = "meta") -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setProperty("class", classe)
    return rotulo


def _botao(texto: str, classe: str = "", tooltip: str = "") -> QPushButton:
    botao = QPushButton(texto)
    if classe:
        botao.setProperty("class", classe)
    if tooltip:
        botao.setToolTip(tooltip)
    botao.setCursor(Qt.CursorShape.PointingHandCursor)
    botao.setMinimumHeight(ALTURA_BOTAO)
    return botao


def make_button(texto: str, classe: str = "", tooltip: str = "") -> QPushButton:
    """Botão público com tooltip e altura consistentes."""
    return _botao(texto, classe, tooltip)


class StatCard(QFrame):
    """KPI com valor real injetado. Sem valor, exibe '—' (nunca zero falso)."""

    def __init__(self, titulo: str, valor: str = "—", *, icone: str = "",
                 hint: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setProperty("class", "card")
        self.titulo = titulo
        self.valor = "—"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        if icone:
            simbolo = QLabel(icone)
            simbolo.setFont(QFont("Segoe UI Symbol", 20))
            simbolo.setFixedWidth(28)
            simbolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            simbolo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(simbolo)

        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        coluna.addWidget(_rotulo(titulo.upper(), "meta"))
        self.rotulo_valor = QLabel("—")
        self.rotulo_valor.setProperty("class", "subtitulo")
        coluna.addWidget(self.rotulo_valor)
        self.rotulo_hint = _rotulo(hint)
        self.rotulo_hint.setWordWrap(True)
        coluna.addWidget(self.rotulo_hint)
        layout.addLayout(coluna, 1)
        self.set_valor(valor)
        if hint:
            self.set_hint(hint)

    def set_valor(self, valor: object) -> None:
        """Aceita qualquer dado real; ausência é representada por '—'."""
        self.valor = "—" if valor is None else str(valor)
        self.rotulo_valor.setText(self.valor)
        self.setToolTip(f"{self.titulo}: {self.valor}")

    def set_hint(self, hint: str) -> None:
        self.rotulo_hint.setText(hint)
        self.rotulo_hint.setVisible(bool(hint))


class ProgressStep(QWidget):
    """ Uma etapa do progresso: texto + ícone de estado (nunca só cor). """

    def __init__(self, rotulo: str, estado: str = "pendente",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("progressStep")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)
        self.icone = QLabel()
        self.icone.setFont(QFont("Segoe UI Symbol", 14))
        self.icone.setFixedWidth(18)
        self.icone.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.texto = _rotulo(rotulo)
        layout.addWidget(self.icone)
        layout.addWidget(self.texto, 1)
        self.set_estado(estado)

    def set_estado(self, estado: str) -> None:
        self._estado = estado if estado in _ESTADOS else "pendente"
        simbolo, tom = _ESTADOS[self._estado]
        self.icone.setText(simbolo)
        self.icone.setProperty("status", tom if tom != "neutro" else "")
        _polir(self.icone)
        self.setToolTip(f"{self.texto.text()}: {self._estado}")

    @property
    def estado(self) -> str:
        return getattr(self, "_estado", "pendente")


class StatusChip(QLabel):
    """Status com texto e ícone; cor é reforçada por símbolo e legenda."""

    def __init__(self, texto: str, tom: str = "neutro",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("class", "chip")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._texto = texto
        self.set_tom(tom)

    def set_tom(self, tom: str) -> None:
        self._tom = tom if tom in _TONS else "neutro"
        simbolo, status = _TONS[self._tom]
        self.setProperty("status", status if status != "neutro" else "")
        _polir(self)
        self._redesenhar()

    def set_texto(self, texto: str) -> None:
        self._texto = texto
        self._redesenhar()

    def _redesenhar(self) -> None:
        simbolo = _TONS[self._tom][0]
        self.setText(f"{simbolo} {self._texto}".strip())
        self.setToolTip(self._texto)

    @property
    def tom(self) -> str:
        return getattr(self, "_tom", "neutro")


class EmptyState(QFrame):
    """Estado vazio com mensagem e ação opcional (sem dados inventados)."""

    acao_solicitada = pyqtSignal()

    def __init__(self, titulo: str, descricao: str = "", *, acao: str = "",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("class", "card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(MARGEM, MARGEM, MARGEM, MARGEM)
        layout.setSpacing(ESPACO)
        self.rotulo_titulo = _rotulo(titulo, "subtitulo")
        self.rotulo_descricao = _rotulo(descricao)
        self.rotulo_descricao.setWordWrap(True)
        self.botao_acao = _botao(acao or "Tentar novamente", "primary")
        self.botao_acao.clicked.connect(self.acao_solicitada)
        layout.addWidget(self.rotulo_titulo)
        layout.addWidget(self.rotulo_descricao)
        layout.addWidget(self.botao_acao, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        self.definir_texto(titulo, descricao)
        self.definir_acao(acao)

    def definir_texto(self, titulo: str, descricao: str = "") -> None:
        self.rotulo_titulo.setText(titulo)
        self.rotulo_descricao.setText(descricao)
        self.rotulo_descricao.setVisible(bool(descricao))

    def definir_acao(self, texto: str) -> None:
        self.botao_acao.setText(texto or "Tentar novamente")
        self.botao_acao.setVisible(bool(texto))
        if not texto:
            self.botao_acao.setToolTip("Nenhuma ação disponível para este estado")


class ErrorState(QFrame):
    """Estado de erro com mensagem e nova tentativa explícita."""

    tentar_novamente = pyqtSignal()

    def __init__(self, mensagem: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("class", "card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(MARGEM, MARGEM, MARGEM, MARGEM)
        layout.setSpacing(ESPACO)
        self.rotulo_titulo = _rotulo("Não foi possível carregar", "subtitulo")
        self.rotulo_mensagem = _rotulo("")
        self.rotulo_mensagem.setWordWrap(True)
        self.botao_tentar = _botao("Tentar novamente", "primary")
        self.botao_tentar.clicked.connect(self.tentar_novamente)
        layout.addWidget(self.rotulo_titulo)
        layout.addWidget(self.rotulo_mensagem)
        layout.addWidget(self.botao_tentar, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        self.definir_mensagem(mensagem)

    def definir_mensagem(self, mensagem: str) -> None:
        texto = mensagem or "Motivo não informado pelo serviço."
        self.rotulo_mensagem.setText(texto)
        self.setToolTip(texto)


class LoadingState(QFrame):
    """Carregamento indeterminado (sem denominador conhecido)."""

    def __init__(self, mensagem: str = "Carregando…",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("class", "card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(MARGEM, MARGEM, MARGEM, MARGEM)
        layout.setSpacing(ESPACO)
        self.rotulo = _rotulo(mensagem)
        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        self.barra.setTextVisible(False)
        layout.addWidget(self.rotulo)
        layout.addWidget(self.barra)
        layout.addStretch(1)

    def definir_mensagem(self, mensagem: str) -> None:
        self.rotulo.setText(mensagem)


class TableView(QTableWidget):
    """Tabela com cabeçalho fixo, linhas de 40px e sinais tipados."""

    selecao_mudou = pyqtSignal(int)
    linha_ativada = pyqtSignal(int)

    def __init__(self, colunas: Iterable[str], parent: QWidget | None = None):
        super().__init__(parent)
        colunas = list(colunas)
        self.setColumnCount(len(colunas))
        self.setHorizontalHeaderLabels(colunas)
        self.setObjectName("dataTable")

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(ALTURA_LINHA)
        cabecalho = self.horizontalHeader()
        cabecalho.setFixedHeight(36)
        cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        cabecalho.setStretchLastSection(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(ALTURA_LINHA + 36)

        self.currentCellChanged.connect(self._ao_mudar_selecao)
        self.cellDoubleClicked.connect(lambda linha, _coluna: self.linha_ativada.emit(linha))

    def _ao_mudar_selecao(self, linha: int, _coluna: int, _antes: int, _antes_col: int) -> None:
        if linha >= 0:
            self.selecao_mudou.emit(linha)

    def limpar(self) -> None:
        with QSignalBlocker(self):
            self.setRowCount(0)

    def adicionar_linha(self, valores: Iterable[object]) -> int:
        linha = self.rowCount()
        self.insertRow(linha)
        for coluna, valor in enumerate(valores):
            texto = "—" if valor is None else str(valor)
            item = QTableWidgetItem(texto)
            item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            item.setToolTip(texto)
            self.setItem(linha, coluna, item)
        self.setRowHeight(linha, ALTURA_LINHA)
        return linha

    def definir_linhas(self, linhas: Iterable[Iterable[object]] | None) -> None:
        self.limpar()
        for valores in linhas or ():
            self.adicionar_linha(valores)

    def dados_linha(self, linha: int) -> list[str]:
        return [self.item(linha, col).text() if self.item(linha, col) else ""
                for col in range(self.columnCount())]

    def linha_atual(self) -> int:
        return self.currentRow()


class StateStack(QStackedWidget):
    """Quatro estados explícitos: vazio, carregando, erro e dados."""

    tentar_novamente = pyqtSignal()
    acao_solicitada = pyqtSignal()
    estado_mudou = pyqtSignal(str)

    _INDICES = {"vazio": 0, "carregando": 1, "erro": 2, "dados": 3}

    def __init__(self, *, colunas: Iterable[str] | None = None,
                 vista: QWidget | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("stateStack")

        self.vazio = EmptyState("Nada por aqui", "Os dados serão exibidos quando disponíveis.")
        self.carregando = LoadingState()
        self.erro = ErrorState()
        self.tabela = TableView(colunas or []) if vista is None and colunas else None
        self.vista = vista if vista is not None else self.tabela

        self.addWidget(self.vazio)
        self.addWidget(self.carregando)
        self.addWidget(self.erro)
        if self.vista is not None:
            self.addWidget(self.vista)
        else:
            self.addWidget(QWidget(self))

        self.vazio.acao_solicitada.connect(self.acao_solicitada)
        self.vazio.acao_solicitada.connect(self.tentar_novamente)
        self.erro.tentar_novamente.connect(self.tentar_novamente)
        self.currentChanged.connect(lambda _i: self.estado_mudou.emit(self.estado))
        self.setCurrentIndex(0)

    @property
    def estado(self) -> str:
        indice = self.currentIndex()
        return next((nome for nome, i in self._INDICES.items() if i == indice), "vazio")

    def mostrar_vazio(self, titulo: str = "Nada por aqui", descricao: str = "",
                      acao: str = "") -> None:
        self.vazio.definir_texto(titulo, descricao)
        self.vazio.definir_acao(acao)
        self.setCurrentIndex(0)

    def mostrar_carregando(self, mensagem: str = "Carregando…") -> None:
        self.carregando.definir_mensagem(mensagem)
        self.setCurrentIndex(1)

    def mostrar_erro(self, mensagem: str) -> None:
        self.erro.definir_mensagem(mensagem)
        self.setCurrentIndex(2)

    def mostrar_dados(self) -> None:
        if self.vista is not None:
            self.setCurrentIndex(3)


class CollapsibleSidebar(QWidget):
    """Navegação lateral recolhível: 224px expandida, 64px recolhida."""

    pagina_solicitada = pyqtSignal(str)
    colapso_mudou = pyqtSignal(bool)

    def __init__(self, itens: Iterable[dict], parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(LARGURA_SIDEBAR)
        self._colapsado = False
        self.botoes: dict[str, QPushButton] = {}
        self._rotulos: dict[str, QLabel] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(2)

        cabecalho = QHBoxLayout()
        cabecalho.setContentsMargins(12, 0, 12, 8)
        self.marca = QLabel("NIA")
        self.marca.setProperty("class", "subtitulo")
        self.submarca = _rotulo("PLUGIN FACTORY")
        self.botao_recolher = _botao("◀", "", "Recolher menu lateral")
        self.botao_recolher.setObjectName("collapseButton")
        self.botao_recolher.setFixedSize(28, 28)
        self.botao_recolher.clicked.connect(self.alternar)
        cabecalho.addWidget(self.marca)
        cabecalho.addWidget(self.submarca, 1)
        cabecalho.addWidget(self.botao_recolher)
        layout.addLayout(cabecalho)

        for item in itens:
            chave = item["chave"]
            botao = QPushButton()
            botao.setObjectName("sidebarNavItem")
            botao.setProperty("active", False)
            botao.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            botao.setMinimumHeight(40)
            botao.setToolTip(item.get("tooltip", item["titulo"]))
            linha = QHBoxLayout(botao)
            linha.setContentsMargins(12, 0, 8, 0)
            linha.setSpacing(12)
            icone = QLabel(item.get("icone", "•"))
            icone.setFont(QFont("Segoe UI Symbol", 18))
            icone.setFixedWidth(24)
            icone.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icone.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            rotulo = _rotulo(item["titulo"])
            rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            linha.addWidget(icone)
            linha.addWidget(rotulo, 1)
            botao.clicked.connect(lambda _c, c=chave: self._ao_clicar(c))
            self.botoes[chave] = botao
            self._rotulos[chave] = rotulo
            layout.addWidget(botao)

        layout.addStretch(1)
        self.rodape = _rotulo("v1 · sem chat embutido")
        self.rodape.setWordWrap(True)
        layout.addWidget(self.rodape)
        self.colapsar(False)

    def _ao_clicar(self, chave: str) -> None:
        self.definir_ativa(chave)
        self.pagina_solicitada.emit(chave)

    def definir_ativa(self, chave: str) -> None:
        for atual, botao in self.botoes.items():
            ativa = atual == chave
            botao.setProperty("active", ativa)
            _polir(botao)

    def colapsar(self, valor: bool) -> None:
        self._colapsado = bool(valor)
        self.setFixedWidth(LARGURA_RECOLHIDA if self._colapsado else LARGURA_SIDEBAR)
        self.setProperty("collapsed", self._colapsado)
        self.submarca.setVisible(not self._colapsado)
        self.rodape.setVisible(not self._colapsado)
        for rotulo in self._rotulos.values():
            rotulo.setVisible(not self._colapsado)
        self.botao_recolher.setText("▶" if self._colapsado else "◀")
        self.botao_recolher.setToolTip("Expandir menu lateral" if self._colapsado
                                       else "Recolher menu lateral")
        _polir(self)
        self.colapso_mudou.emit(self._colapsado)

    def alternar(self) -> None:
        self.colapsar(not self._colapsado)

    @property
    def colapsado(self) -> bool:
        return self._colapsado

    @property
    def esta_colapsado(self) -> bool:
        return self._colapsado


class HeaderBar(QFrame):
    """Cabeçalho com título, busca opcional (Ctrl+F) e ações à direita."""

    busca_mudou = pyqtSignal(str)
    busca_limpa = pyqtSignal()

    def __init__(self, titulo: str = "", *, subtitulo: str = "",
                 mostrar_busca: bool = False, nivel: str = "subtitulo",
                 acoes: Iterable[QPushButton] | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("topBar")
        self.setFixedHeight(ALTURA_TOPO)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)

        self.rotulo_titulo = _rotulo(titulo, "titulo" if nivel == "titulo" else "subtitulo")
        self.rotulo_subtitulo = _rotulo(subtitulo)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(self.rotulo_titulo)
        textos.addWidget(self.rotulo_subtitulo)
        self.rotulo_subtitulo.setVisible(bool(subtitulo))
        layout.addLayout(textos)

        self.busca = QLineEdit()
        self.busca.setObjectName("buscaGlobal")
        self.busca.setPlaceholderText("Buscar (Ctrl+F)")
        self.busca.setFixedWidth(280)
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self.busca_mudou)
        self.busca.returnPressed.connect(self.busca_limpa)
        self.busca.setVisible(mostrar_busca)
        layout.addWidget(self.busca)

        layout.addStretch(1)
        self._acoes = QHBoxLayout()
        self._acoes.setSpacing(4)
        layout.addLayout(self._acoes)
        for acao in acoes or ():
            self.adicionar_acao(acao)

    def adicionar_acao(self, botao: QPushButton) -> None:
        self._acoes.addWidget(botao)

    def definir_titulo(self, titulo: str) -> None:
        self.rotulo_titulo.setText(titulo)

    def definir_subtitulo(self, subtitulo: str) -> None:
        self.rotulo_subtitulo.setText(subtitulo)
        self.rotulo_subtitulo.setVisible(bool(subtitulo))

    def focar_busca(self) -> None:
        if self.busca.isVisible():
            self.busca.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.busca.selectAll()

    def limpar_busca(self) -> None:
        if self.busca.text():
            self.busca.clear()
        self.busca_limpa.emit()
