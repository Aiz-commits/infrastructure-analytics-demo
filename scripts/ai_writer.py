"""Audit memo and contractor email. The AI sees findings only; every number it writes is checked."""
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from . import llm

LANGUAGES = {'fr': 'French', 'en': 'English'}
_NUMBER = re.compile(r'\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*')
_PAIR = re.compile(r'D\d+ → D\d+')
TITLES_FR = {'retention': 'Retenue de garantie', 'net': 'Net HT = travaux − retenue', 'vat': 'TVA',
             'ttc': 'TTC = net HT + TVA', 'cumulative': 'Cumul HT = cumul précédent + travaux du mois',
             'continuity': 'Continuité avec le décompte précédent', 'sequence': 'Suite des numéros de décompte',
             'missing': 'Valeur non trouvée dans le fichier', 'uncertain': 'Libellé incertain pour une valeur lue',
             'contract_ceiling': 'Plafond du marché (cumul TTC ≤ montant du marché)',
             'bpu_price': 'Prix unitaires conformes au BPU', 'bpu_quantity': 'Quantités dans les limites du marché',
             'bpu_line_amounts': 'Montants des lignes = quantité × prix',
             'bpu_total': 'Total des lignes = travaux du mois',
             'site_photo_missing': 'Photo de chantier par ligne facturée',
             'site_progress': 'Avancement facturé vs photos de chantier'}
FIELDS_FR = {'works': 'travaux du mois HT', 'previous': 'cumul précédent HT', 'cumulative': 'cumul HT',
             'retention': 'retenue', 'net': 'net HT', 'vat': 'TVA', 'ttc': 'total TTC'}
# English evidence phrases -> French, longest first so "previous cumulative HT" wins over "cumulative HT".
EVIDENCE_FR = [('skipped — no previous décompte', 'non vérifié — pas de décompte précédent'),
               ('of contract TTC', 'du marché TTC'),
               ('not found in the file; never invented', 'non trouvée dans le fichier ; jamais inventée'),
               ('statement number missing', 'numéro de décompte manquant'), ('consecutive numbers', 'numéros consécutifs'),
               ('missing input value', 'valeur manquante'), ('sequence gap', 'numéros manquants'),
               ('different project', 'projet différent'), ('previous available:', 'précédent disponible :'),
               ('has no matching label', 'sans libellé correspondant'), ('works of month HT', 'travaux du mois HT'),
               ('previous cumulative HT', 'cumul précédent HT'), ('cumulative HT', 'cumul HT'),
               ('retention', 'retenue'), ('VAT', 'TVA'), ('projects', 'projets'), (' and ', ' et '),
               ('cell ', 'cellule ')]
# Phase 4 evidence (bpu_* findings only), applied in this order.
BPU_EVIDENCE_FR = [
    ('no line table (lines are only read from Excel files in this demo)',
     'pas de tableau de lignes (lignes lues uniquement dans les fichiers Excel dans cette démo)'),
    ('no price list for project', 'pas de bordereau de prix pour le projet'),
    ('no readable unit price', 'aucun prix unitaire lisible'), ('no readable quantity', 'aucune quantité lisible'),
    ('no line with readable quantity, price and amount', 'aucune ligne lisible (quantité, prix et montant)'),
    ('missing works of month HT', 'travaux du mois HT manquants'), ('every line checked', 'toutes les lignes vérifiées'),
    ('code not in the BPU', 'code absent du BPU'), ('code missing', 'code manquant'),
    ('unreadable quantity', 'quantité illisible'), ('unreadable unit price', 'prix unitaire illisible'),
    ('unreadable amount', 'montant illisible'), ('lines total', 'total des lignes'),
    ('works of month HT', 'travaux du mois HT'), ('billed', 'facturé'), ('expected', 'attendu'),
    ('amount ', 'montant '), ('cumulative ', 'cumul '), ('> contract', '> marché'), ('rows ', 'lignes '),
    ('row ', 'ligne '), (': ', ' : '), ('; ', ' ; ')]
_EN_NUMBER = re.compile(r'\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+')
# Phase 5 evidence (site_* findings only), applied in this order.
SITE_EVIDENCE_FR = [('every photographed zone is in line with the bill',
                     'chaque zone photographiée est cohérente avec la facture'),
                    ('every billed line has a photo', 'chaque ligne facturée a une photo'),
                    ('no photo could be read', 'aucune photo lisible'), ('no photo for', 'pas de photo pour'),
                    ('photo shows about', 'la photo montre environ'), ('check this zone', 'à vérifier sur site'),
                    ('billed', 'facturé'), (': ', ' : '), ('; ', ' ; ')]
# Site photo hints stay out of the contractor email, even when the AI drafts it (Phase 5).
SITE_WORDS = re.compile(r'photo|check this zone|vérifier sur site', re.I)
_CODE = re.compile(r'\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b')  # BPU codes such as DEMO-EP-02
SEVERITY_WORDS = re.compile(r'\b(WARNING|REVIEW|SKIPPED)\b')


@dataclass(frozen=True)
class Texts:
    memo: str
    email_subject: str
    email_body: str
    ai_used: bool


def _evidence(finding, language):
    text = finding.evidence
    if language == 'fr':
        pairs = (BPU_EVIDENCE_FR if finding.id.startswith('bpu_') else
                 SITE_EVIDENCE_FR if finding.id.startswith('site_') else EVIDENCE_FR)
        for english, french in pairs:
            text = text.replace(english, french)
        text = _EN_NUMBER.sub(_fr_number, text)
    return text


def _fr_number(match):
    """'5,400,000.00' -> '5 400 000,00'; '80.84' -> '80,84' (cell names like D37 have no separators)."""
    whole, _, decimals = match.group().partition('.')
    return whole.replace(',', ' ') + (f',{decimals}' if decimals else '')


def findings_json(findings, project='', number=None, language='en'):
    rows = [{'id': f.id, 'severity': f.severity, 'title': _label(f, language),
             'amounts': {k: f'{v:.2f}' for k, v in f.amounts.items()},
             'difference': None if f.difference is None else f'{f.difference:.2f}', 'evidence': _evidence(f, language)}
            for f in findings]
    return json.dumps({'project': project, 'statement_number': number, 'currency': 'DH', 'findings': rows},
                      ensure_ascii=False, indent=1)


def format_amount(value, language):
    text = f'{value:,.2f}'
    return text.replace(',', ' ').replace('.', ',') if language == 'fr' else text


def _to_decimal(token):
    token = re.sub(r'[   ]', '', token)
    if ',' in token and '.' in token:
        decimal_mark = ',' if token.rfind(',') > token.rfind('.') else '.'
        token = token.replace('.' if decimal_mark == ',' else ',', '').replace(',', '.')
    else:
        for mark in (',', '.'):
            if mark in token:
                parts = token.split(mark)
                decimal = len(parts) == 2 and 1 <= len(parts[1]) <= 2
                token = token.replace(mark, '.') if decimal else token.replace(mark, '')
    try:
        return Decimal(token)
    except InvalidOperation:
        return None


def extract_numbers(text):
    return [value for value in (_to_decimal(m.group()) for m in _NUMBER.finditer(text or '')) if value is not None]


def allowed_numbers(findings, policy, project='', number=None):
    allowed = set(extract_numbers(findings_json(findings, project, number)))
    allowed.update({policy.retention_rate * 100, policy.vat_rate * 100})
    return {value.quantize(Decimal('0.01')) for value in allowed}


def unsupported_numbers(text, allowed, tolerance):
    found = []
    for value in extract_numbers(text):
        value = value.quantize(Decimal('0.01'))
        if not any(abs(value - a) <= tolerance for a in allowed):
            found.append(value)
    return found


def _label(finding, language):
    if language != 'fr':
        return finding.title
    kind, _, field = finding.id.partition(':')
    if kind.startswith('site_'):
        return TITLES_FR[kind]
    if kind.startswith('bpu_'):
        skipped = f' — non vérifié : {_evidence(finding, language)}' if finding.severity == 'SKIPPED' else ''
        return TITLES_FR[kind] + skipped
    title, pct = finding.title, re.search(r'\d+%', finding.title)
    if kind == 'retention' and pct:
        base = f'Retenue de garantie {pct.group()} des travaux'
    elif kind == 'vat' and pct:
        base = f'TVA {pct.group()} du ' + ('net HT' if 'net HT' in title else 'montant des travaux HT')
    else:
        base = TITLES_FR.get(kind, title)
    if field:
        base = f'{base} : {FIELDS_FR.get(field, field)}'
    pair = _PAIR.search(title)
    if pair:
        base = f'{base} ({pair.group()})'
    if 'different project' in title:
        base += ' — projet différent'
    missing = re.search(r'missing (D\d+(?:, D\d+)*)$', title)
    if missing:
        base += f' — manquant : {missing.group(1)}'
    if '— skipped' in title:
        base += ' — non vérifié (valeur manquante)'
    return base


def _line(finding, language, with_evidence):
    a = lambda key: format_amount(finding.amounts[key], language)
    if 'stated' in finding.amounts and 'expected' in finding.amounts and finding.difference is not None:
        if language == 'fr':
            text = (f'{_label(finding, language)} : montant déclaré {a("stated")} DH, attendu {a("expected")} DH, '
                    f'écart {format_amount(finding.difference, language)} DH')
        else:
            text = (f'{_label(finding, language)}: stated {a("stated")} DH, expected {a("expected")} DH, '
                    f'difference {format_amount(finding.difference, language)} DH')
    else:
        text = _label(finding, language)
    if finding.id.startswith('bpu_') and finding.severity == 'REVIEW':  # name the lines, also to the contractor
        return f'- {text} ({_evidence(finding, language)})'
    if finding.id.startswith('site_') and finding.severity == 'WARNING':  # name the zones (memo only: WARNING)
        return f'- {text} ({_evidence(finding, language)})'
    return f'- {text}' + (f' ({finding.evidence})' if with_evidence and language == 'en' and finding.evidence else '')


def template_texts(findings, language, policy=None, project='', number=None):
    fr = language == 'fr'
    groups = {s: [f for f in findings if f.severity == s] for s in ('REVIEW', 'WARNING', 'SKIPPED', 'OK')}
    ref = f'D{number}' if number is not None else ('décompte' if fr else 'statement')
    where = f' — {project}' if project else ''
    heads = (('À justifier', 'Points d’attention', 'Contrôles non effectués', 'Contrôles conformes') if fr else
             ('Requires justification', 'Warnings', 'Checks skipped', 'Checks passed'))
    memo = [f'# {"Note d’audit" if fr else "Audit memo"} — {ref}{where}', '']
    for (severity, items), head in zip(groups.items(), heads):
        if items:
            memo += [f'## {head}'] + [_line(f, language, severity != 'OK') for f in items] + ['']
    memo.append('Les points ci-dessus demandent une justification ; ils ne constituent pas une conclusion définitive.'
                if fr else 'The points above require justification; they are not a final conclusion.')
    reviews = groups['REVIEW']
    subject = (f'Décompte {ref}{where} : demande de justification' if fr else
               f'Statement {ref}{where}: request for justification')
    if fr:
        intro = [f'Madame, Monsieur,', '', f'Nous avons examiné le décompte {ref}{where}.']
        ask = (['Les points suivants demandent une justification :'] + [_line(f, 'fr', False) for f in reviews]
               if reviews else ['Aucun point ne demande de justification à ce stade.'])
        close = ['', 'Merci de nous transmettre les pièces justificatives ou un décompte corrigé.', '',
                 'Cordialement,', 'Le contrôleur de projet']
    else:
        intro = ['Dear Sir or Madam,', '', f'We have reviewed statement {ref}{where}.']
        ask = (['The following points require justification:'] + [_line(f, 'en', False) for f in reviews]
               if reviews else ['No point requires justification at this stage.'])
        close = ['', 'Please send supporting documents or a corrected statement.', '', 'Kind regards,',
                 'Project controller']
    return Texts('\n'.join(memo), subject, '\n'.join(intro + [''] + ask + close), False)


def build_prompt(findings, language, project='', number=None):
    return (f'You are a neutral construction audit assistant. Write in {LANGUAGES.get(language, "English")}.\n'
            'Use only the findings JSON below. Rules:\n'
            '- Never calculate. Use only numbers that appear in the JSON, copied exactly (you may format them).\n'
            '- No cell addresses, no dates, no numbered lists; use "-" bullets.\n'
            '- Neutral tone: say "requires justification". Never say fraud or confirmed error.\n'
            '- In both the memo and the email, one bullet per finding with severity REVIEW, using its title, '
            'stated, expected and difference amounts. In the memo only, mention findings with severity WARNING '
            '(points to watch) or SKIPPED (not checked) in one short sentence, or say nothing if there are none.\n'
            '- Never write the words OK, WARNING, REVIEW or SKIPPED: they are internal codes. '
            'Use the titles as written in the JSON.\n'
            '- Write amounts with thousands separators and "DH": 12,300.00 DH in English, 12 300,00 DH in French.\n'
            'Output exactly this format:\n### MEMO\n<short audit memo>\n### EMAIL\nSubject: <subject>\n'
            '<polite email to the contractor asking for justification of each REVIEW finding>\n\n'
            f'Findings JSON:\n{findings_json(findings, project, number, language)}')


def site_block(findings, language):
    """Site zones for the memo, written by Python: the AI never sees or words site findings."""
    warnings = [f for f in findings if f.id.startswith('site_') and f.severity == 'WARNING']
    if not warnings:
        return ''
    head = 'À vérifier sur site :' if language == 'fr' else 'Points to check on site:'
    return '\n\n' + '\n'.join([head] + [f'- {_evidence(f, language)}' for f in warnings])


def _keeps_review_amounts(memo, findings, tolerance):
    found = extract_numbers(memo)
    return all(any(abs(n - abs(f.difference)) <= tolerance for n in found)
               for f in findings if f.severity == 'REVIEW' and f.difference is not None)


def parse_sections(text):
    match = re.search(r'###\s*MEMO\s*\n(.*?)\n###\s*EMAIL\s*\n\s*Subject:\s*(.+?)\n(.*)', text or '', re.S | re.I)
    if not match:
        return None
    memo, subject, body = (part.strip() for part in match.groups())
    return (memo, subject, body) if memo and subject and body else None


def write_texts(findings, language, policy, api_key, ask=llm.ask_text, *, project='', number=None):
    fallback = template_texts(findings, language, policy, project=project, number=number)
    if not api_key:
        return fallback
    allowed = allowed_numbers(findings, policy, project, number)
    prompt = build_prompt([f for f in findings if not f.id.startswith('site_')], language, project, number)
    site = any(f.id.startswith('site_') for f in findings)
    zones = {code for f in findings if f.id.startswith('site_') and f.severity == 'WARNING'
             for code in _CODE.findall(f.evidence)}
    review_codes = {code for f in findings if f.severity == 'REVIEW' for code in _CODE.findall(f.evidence)}
    site_only = zones - review_codes  # a zone that is also a REVIEW line may be named to the contractor
    for _ in range(2):
        reply = ask(prompt, api_key)
        if reply is None:
            return fallback
        parts = parse_sections(reply)
        text = ' '.join(parts or ())
        email = parts[1] + ' ' + parts[2] if parts else ''
        if parts and site and (SITE_WORDS.search(email) or any(zone in email for zone in site_only)):
            continue
        if (parts and not unsupported_numbers(text, allowed, policy.tolerance) and not SEVERITY_WORDS.search(text)
                and _keeps_review_amounts(parts[0], findings, policy.tolerance)):
            return Texts(parts[0] + site_block(findings, language), parts[1], parts[2], True)
    return fallback
