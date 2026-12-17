"""Review themes and regions, shared by the review index (metadata) and the evaluation (relevance labels)."""

import re
import unicodedata

THEMES = {
    "late": r"atras|prazo|nao recebi|nao chegou|ainda nao|aguardando|nao foi entregue",
    "missing": r"falt|so (?:veio|chegou) (?:um|uma|1)|apenas (?:um|uma|1)|veio so|incomplet",
    "damaged": r"quebrad|danific|defeit|errad|diferente|trocad|amassad|riscad|nao funciona",
    "noreply": r"contato|resposta|retorno|chamado|\bsac\b|atendimento|reclam",
    "refund": r"reembols|estorn|devol|dinheiro de volta|cancel",
    "quality": r"qualidade|pessim|ruim|fragil",
    "fast": r"rapid|antes do prazo|chegou antes|no prazo",
    "asdescribed": r"conforme|como (?:anunciado|descrito)|igual|correspond",
    "satisfied": r"recomendo|satisfeit|otim|excelent|adorei|gostei|perfeit|amei",
    "packaging": r"embala",
}
THEME_PATTERNS = {name: re.compile(pattern) for name, pattern in THEMES.items()}

THEME_LABELS = {
    "late": "late or not received", "missing": "missing item", "damaged": "damaged, wrong or defective",
    "noreply": "no reply from support", "refund": "refund or return", "quality": "quality",
    "fast": "fast or on-time delivery", "asdescribed": "as described", "satisfied": "satisfied",
    "packaging": "packaging",
}

REGIONS = {
    "N": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
    "NE": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "CW": ["DF", "GO", "MS", "MT"],
    "SE": ["ES", "MG", "RJ", "SP"],
    "S": ["PR", "RS", "SC"],
}
STATE_REGION = {state: region for region, states in REGIONS.items() for state in states}
REGION_NAMES = {"N": "North", "NE": "Northeast", "CW": "Centre-West", "SE": "Southeast", "S": "South"}


def fold(text):
    """Lower-case and remove accents, so 'não' and 'nao' match the same pattern."""
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()


def themes_of(text):
    folded = fold(text)
    return [name for name, pattern in THEME_PATTERNS.items() if pattern.search(folded)]
