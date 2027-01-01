# Patógenos comunes: su análisis se marca solo al crearlo y el administrador puede cambiarlo.

COMMON_PATHOGENS = ("salmonella", "listeria", "monocytogenes", "e. coli", "e.coli", "escherichia")


def is_common_pathogen(name: str) -> bool:
    return any(pathogen in name.lower() for pathogen in COMMON_PATHOGENS)
