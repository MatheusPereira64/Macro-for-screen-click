"""
Perfis de macro: vários conjuntos nomeados de configurações (posição, tecla,
cliques, intervalo, botão e movimento automático), salvos localmente.

Arquivo: profiles.json, na mesma pasta do settings.json (veja settings.py):
    {"format": 2, "active": "Padrão", "profiles": [{"name": "Padrão", "x": 960, ...}]}

Compatibilidade: se profiles.json ainda não existe, o settings.json das versões
anteriores (um único conjunto de configurações) vira o perfil "Padrão". O
arquivo antigo não é alterado.

Segurança dos dados:
  - cada campo inválido volta ao padrão individualmente (settings.from_dict);
  - antes de regravar um arquivo que precisou de correções, uma cópia .bak é feita;
  - um arquivo ilegível (JSON corrompido) é movido para profiles.corrupt-<data>.json
    e nunca é sobrescrito;
  - perfis "travados" (em uso pelo macro/movimento) não podem ser editados,
    renomeados nem excluídos, e o perfil ativo não pode ser trocado.

Sem Tkinter: tudo aqui é testável isoladamente.
"""

import json
import re
import shutil
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import settings as app_settings
from settings import Settings

FORMAT_VERSION = 2
PROFILES_FILE = "profiles.json"
DEFAULT_PROFILE_NAME = "Padrão"
MAX_PROFILES = 50
MAX_NAME_LENGTH = 40


class ProfileError(ValueError):
    """Operação inválida (nome repetido, perfil inexistente, limite...)."""


class ProfileLockedError(ProfileError):
    """Operação bloqueada porque o perfil está em uso (macro/movimento ativo)."""


def profiles_path() -> Path:
    return app_settings.settings_dir() / PROFILES_FILE


def clean_name(name) -> str:
    """Nome normalizado (espaços colapsados) ou ProfileError com a explicação."""
    if not isinstance(name, str):
        raise ProfileError("O nome do perfil precisa ser um texto.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        raise ProfileError("O nome do perfil não pode conter caracteres de controle.")
    name = re.sub(r"\s+", " ", name).strip()
    if not name:
        raise ProfileError("Digite um nome para o perfil.")
    if len(name) > MAX_NAME_LENGTH:
        raise ProfileError(f"O nome pode ter no máximo {MAX_NAME_LENGTH} caracteres.")
    return name


def _key(name: str) -> str:
    return name.casefold()


class ProfileStore:
    """Coleção ordenada de perfis com um perfil ativo. Nomes são únicos (sem
    diferenciar maiúsculas/minúsculas)."""

    def __init__(self, profiles: Optional[Iterable[Tuple[str, Settings]]] = None,
                 active: Optional[str] = None):
        self._profiles: Dict[str, Settings] = {}
        self._locked = set()
        for name, s in (profiles or []):
            name = clean_name(name)
            if self._find(name) is not None:
                raise ProfileError(f"Nome de perfil repetido: {name}")
            self._profiles[name] = replace(s)
        if not self._profiles:
            self._profiles[DEFAULT_PROFILE_NAME] = Settings()
        found = self._find(active) if isinstance(active, str) else None
        self._active = found or self.names[0]

    # --- consulta -------------------------------------------------------
    @property
    def names(self) -> List[str]:
        return list(self._profiles)

    @property
    def active(self) -> str:
        return self._active

    @property
    def active_settings(self) -> Settings:
        return replace(self._profiles[self._active])

    def __len__(self):
        return len(self._profiles)

    def __contains__(self, name):
        return isinstance(name, str) and self._find(name) is not None

    def get(self, name: str) -> Settings:
        return replace(self._profiles[self._require(name)])

    def _find(self, name: Optional[str]) -> Optional[str]:
        if not isinstance(name, str):
            return None
        wanted = _key(re.sub(r"\s+", " ", name).strip())
        for existing in self._profiles:
            if _key(existing) == wanted:
                return existing
        return None

    def _require(self, name: str) -> str:
        found = self._find(name)
        if found is None:
            raise ProfileError(f"Perfil não encontrado: {name}")
        return found

    def check_name(self, name, ignore: Optional[str] = None) -> str:
        """Valida um nome novo (ou o novo nome de `ignore`); devolve-o normalizado."""
        return self._check_new_name(name, ignore=self._find(ignore) if ignore else None)

    def copy_name(self, source: str) -> str:
        """Nome sugerido para a cópia: "X (cópia)", "X (cópia 2)"..."""
        base = re.sub(r" \(cópia(?: \d+)?\)$", "", self._require(source))
        base = base[:MAX_NAME_LENGTH - len(" (cópia 99)")].rstrip() or DEFAULT_PROFILE_NAME
        candidate, n = f"{base} (cópia)", 2
        while self._find(candidate) is not None:
            candidate, n = f"{base} (cópia {n})", n + 1
        return candidate

    def _check_new_name(self, name, ignore: Optional[str] = None) -> str:
        name = clean_name(name)
        existing = self._find(name)
        if existing is not None and existing != ignore:
            raise ProfileError(f"Já existe um perfil chamado “{existing}”.")
        return name

    def _check_unlocked(self, name: str, action: str) -> None:
        if name in self._locked:
            raise ProfileLockedError(
                f"O perfil “{name}” está em uso. Pare o macro e o movimento para {action}.")

    def unique_name(self, base: str) -> str:
        """base, ou "base (2)", "base (3)"... — sempre válido e inédito."""
        base = clean_name(base)
        if self._find(base) is None:
            return base
        n = 2
        while True:
            suffix = f" ({n})"
            candidate = base[:MAX_NAME_LENGTH - len(suffix)].rstrip() + suffix
            if self._find(candidate) is None:
                return candidate
            n += 1

    # --- travas (perfil em uso) -------------------------------------------
    def lock(self, name: str) -> None:
        self._locked.add(self._require(name))

    def unlock(self, name: str) -> None:
        found = self._find(name)
        self._locked.discard(found)

    def unlock_all(self) -> None:
        self._locked.clear()

    def is_locked(self, name: str) -> bool:
        return self._find(name) in self._locked

    @property
    def any_locked(self) -> bool:
        return bool(self._locked)

    # --- operações ----------------------------------------------------------
    def create(self, name: str, settings: Optional[Settings] = None) -> str:
        if len(self._profiles) >= MAX_PROFILES:
            raise ProfileError(f"Limite de {MAX_PROFILES} perfis atingido.")
        name = self._check_new_name(name)
        self._profiles[name] = replace(settings) if settings is not None else Settings()
        return name

    def duplicate(self, source: str, name: Optional[str] = None) -> str:
        source = self._require(source)
        if name is None:
            name = self.copy_name(source)
        return self.create(name, self._profiles[source])

    def rename(self, old: str, new: str) -> str:
        old = self._require(old)
        self._check_unlocked(old, "renomeá-lo")
        new = self._check_new_name(new, ignore=old)
        # mantém a posição do perfil na lista
        self._profiles = {(new if k == old else k): v for k, v in self._profiles.items()}
        if self._active == old:
            self._active = new
        return new

    def update(self, name: str, settings: Settings) -> None:
        name = self._require(name)
        self._check_unlocked(name, "editá-lo")
        problems: List[str] = []
        clean = app_settings.from_dict(asdict(settings), problems)
        if problems:
            raise ProfileError("Configuração inválida: " + ", ".join(problems))
        self._profiles[name] = clean

    def delete(self, name: str) -> str:
        """Exclui e retorna o perfil que fica ativo depois."""
        name = self._require(name)
        self._check_unlocked(name, "excluí-lo")
        if len(self._profiles) == 1:
            raise ProfileError("Não é possível excluir o único perfil.")
        names = self.names
        index = names.index(name)
        del self._profiles[name]
        if self._active == name:
            remaining = self.names
            self._active = remaining[min(index, len(remaining) - 1)]
        return self._active

    def set_active(self, name: str) -> None:
        name = self._require(name)
        if name != self._active and self._locked:
            raise ProfileLockedError("Pare o macro e o movimento antes de trocar de perfil.")
        self._active = name

    # --- serialização --------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "format": FORMAT_VERSION,
            "active": self._active,
            "profiles": [dict(name=n, **asdict(s)) for n, s in self._profiles.items()],
        }

    @classmethod
    def from_dict(cls, raw) -> Tuple["ProfileStore", List[str]]:
        """
        Reconstrói a coleção a partir do JSON, corrigindo o que for possível.
        Retorna (store, avisos). Lança ValueError se a estrutura não for
        reconhecível (arquivo deve ser tratado como corrompido).
        """
        if not isinstance(raw, dict) or not isinstance(raw.get("profiles"), list):
            raise ValueError("estrutura de perfis não reconhecida")
        warnings: List[str] = []
        fmt = raw.get("format")
        if isinstance(fmt, int) and not isinstance(fmt, bool) and fmt > FORMAT_VERSION:
            warnings.append("O arquivo de perfis é de uma versão mais nova do app; "
                            "campos desconhecidos foram ignorados.")

        store = cls.__new__(cls)
        store._profiles, store._locked = {}, set()
        skipped = fixed = 0
        for index, entry in enumerate(raw["profiles"], start=1):
            if not isinstance(entry, dict):
                skipped += 1
                continue
            if len(store._profiles) >= MAX_PROFILES:
                skipped += 1
                continue
            try:
                name = clean_name(entry.get("name"))
            except ProfileError:
                name = f"Perfil {index}"
                fixed += 1
            if store._find(name) is not None:
                name = store.unique_name(name)
                fixed += 1
            problems: List[str] = []
            store._profiles[name] = app_settings.from_dict(entry, problems)
            if problems:
                fixed += 1

        if not store._profiles:
            store._profiles[DEFAULT_PROFILE_NAME] = Settings()
            if skipped:
                warnings.append("Nenhum perfil válido foi encontrado; o perfil padrão foi criado.")
        if skipped:
            warnings.append(f"{skipped} perfil(is) inválido(s) foram ignorados.")
        if fixed:
            warnings.append(f"{fixed} perfil(is) tinham dados inválidos e foram corrigidos.")

        active = raw.get("active")
        found = store._find(active) if isinstance(active, str) else None
        if found is None and active is not None:
            warnings.append("O perfil ativo salvo não existe mais; o primeiro perfil foi selecionado.")
        store._active = found or store.names[0]
        return store, warnings


@dataclass
class LoadResult:
    store: ProfileStore
    source: str                  # "profiles", "legacy" (settings.json) ou "default"
    warnings: List[str] = field(default_factory=list)
    backup_path: Optional[Path] = None
    # False quando o arquivo existe mas não pôde ser lido (permissão/disco):
    # nesse caso o app não deve sobrescrevê-lo
    safe_to_save: bool = True


def load(path: Optional[Path] = None, legacy_path: Optional[Path] = None) -> LoadResult:
    """
    Carrega os perfis sem nunca perder dados do usuário:
      1. profiles.json válido            -> usado (campos inválidos corrigidos, com .bak;
         se o .bak não puder ser criado, o original fica intacto e a sessão não salva)
      2. profiles.json corrompido        -> movido para profiles.corrupt-*.json; segue para 3
         (se não der para mover, o original fica intacto e a sessão não salva nada)
      3. settings.json antigo (se houver) -> migrado para o perfil "Padrão"
      4. nada disso                       -> perfil "Padrão" com os valores de fábrica
    """
    path = Path(path) if path else profiles_path()
    legacy_path = Path(legacy_path) if legacy_path else app_settings.settings_path()
    warnings: List[str] = []
    backup = None
    preserve_original = False  # True: nunca gravar por cima do arquivo atual

    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            store, parse_warnings = ProfileStore.from_dict(raw)
        except (ValueError, UnicodeDecodeError):
            backup = _move_aside(path)
            if backup is not None:
                warnings.append("O arquivo de perfis estava corrompido e não pôde ser lido. "
                                f"Uma cópia foi guardada em {backup.name}.")
            else:
                # Sem a cópia de recuperação, salvar agora apagaria o único exemplar
                preserve_original = True
                warnings.append("O arquivo de perfis está corrompido e não foi possível guardar "
                                "uma cópia dele. Para não perdê-lo, ele foi mantido como está e "
                                "os perfis não serão salvos nesta sessão.")
        except OSError as exc:
            # Não conseguimos ler (permissão, disco): não mexe no arquivo
            warnings.append(f"Não foi possível ler os perfis ({exc}); usando valores padrão.")
            return LoadResult(ProfileStore(), "default", warnings, safe_to_save=False)
        else:
            if parse_warnings:
                # Gravar a versão corrigida descartaria o que foi ignorado/corrigido:
                # só é seguro com a cópia .bak do original
                backup = _copy_backup(path)
                if backup is None:
                    parse_warnings.append(
                        "Não foi possível guardar a cópia de segurança (profiles.json.bak) do "
                        "arquivo original. Para não perdê-lo, ele foi mantido como está e os "
                        "perfis não serão salvos nesta sessão.")
                    return LoadResult(store, "profiles", parse_warnings, None, safe_to_save=False)
            return LoadResult(store, "profiles", parse_warnings, backup)

    if legacy_path.exists():
        try:
            raw = json.loads(legacy_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            raw = None
        if isinstance(raw, dict):
            problems: List[str] = []
            migrated = app_settings.from_dict(raw, problems)
            if problems:
                warnings.append("Algumas configurações antigas eram inválidas e voltaram ao padrão.")
            store = ProfileStore([(DEFAULT_PROFILE_NAME, migrated)])
            return LoadResult(store, "legacy", warnings, backup, safe_to_save=not preserve_original)

    return LoadResult(ProfileStore(), "default", warnings, backup, safe_to_save=not preserve_original)


def save(store: ProfileStore, path: Optional[Path] = None) -> bool:
    return app_settings.write_json_atomic(Path(path) if path else profiles_path(), store.to_dict())


def _move_aside(path: Path) -> Optional[Path]:
    target = path.with_name(f"{path.stem}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}")
    n = 2
    while target.exists():
        target = path.with_name(
            f"{path.stem}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}-{n}{path.suffix}")
        n += 1
    try:
        path.replace(target)
        return target
    except OSError:
        return None


def _copy_backup(path: Path) -> Optional[Path]:
    target = path.with_name(path.name + ".bak")
    try:
        shutil.copy2(path, target)
        return target
    except OSError:
        return None
