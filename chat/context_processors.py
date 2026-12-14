from .i18n import BILINGUAL, get_language


def i18n(request):
    # ``lang`` still drives date formatting and the HTML lang attribute, while
    # ``t`` always contains Chinese/Russian bilingual labels.
    return {
        "lang": get_language(request),
        "t": BILINGUAL,
    }
