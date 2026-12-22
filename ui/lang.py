"""English / French: one choice at the top left of every page. The code stays in English; French is looked up here.

Only what is shown on the page is translated. Checks, saved history and AI prompts keep their English text."""
import re

import streamlit as st

from scripts.ai_writer import _evidence, _label

LANGUAGES = {'English': 'en', 'Français': 'fr'}

WORDS = {
    # menu
    '🏠 Home': '🏠 Accueil', '📊 Portfolio & Risk': '📊 Portefeuille et risque', 'Portfolio & Risk': 'Portefeuille et risque',
    '🗂️ Saved reports (older demo)': '🗂️ Rapports enregistrés (ancienne démo)', 'Saved reports': 'Rapports enregistrés',
    'Overview': "Vue d'ensemble", 'Financial Audit': 'Audit financier', 'Technical Monitoring': 'Suivi technique',
    'Document Analysis': 'Analyse de documents', 'Report Center': 'Centre de rapports',
    'Public-works payment checks · demo': 'Contrôle des paiements de travaux publics · démo',
    'The first version of the project: saved Excel reports. Uploads do not change them.':
        "La première version du projet : des rapports Excel enregistrés. Vos fichiers ne les modifient pas.",
    'All data is synthetic': 'Toutes les données sont fictives', 'Synthetic data': 'Données fictives',
    'Student project · all data is synthetic': 'Projet étudiant · toutes les données sont fictives',
    # home
    'automatic checks': 'contrôles automatiques',
    'document formats read (Excel, new layout, PDF, photo)': 'formats lus (Excel, autre modèle, PDF, photo)',
    'amounts computed by AI': "montant calculé par l'IA", 'human approval per decision': 'validation humaine par décision',
    'planted overpriced items flagged, and no other price': 'prix trop élevés cachés exprès, tous signalés, et aucun autre',
    'planted overpriced items flagged': 'prix trop élevés cachés exprès, signalés',
    'Read': 'Lire', 'Check': 'Contrôler', 'Decide': 'Décider', 'Receive': 'Recevoir', 'Explain': 'Expliquer',
    'Excel, PDF or a phone photo. The AI reads it; you confirm the values.':
        "Excel, PDF ou photo de téléphone. L'IA lit ; vous confirmez les valeurs.",
    'Every rule runs in Python: VAT, retention, continuity, price list, site photos.':
        'Chaque règle tourne en Python : TVA, retenue, continuité, bordereau des prix, photos de chantier.',
    'A clear memo and email. A human approves — on the web, or by phone in the email demo.':
        "Une note et un e-mail clairs. Un humain valide — sur le web, ou par téléphone dans la démo e-mail.",
    'Controller': 'Contrôleur',
    'Reads a décompte, runs every rule in Python and writes the memo.':
        'Lit un décompte, applique chaque règle en Python et écrit la note.',
    'PDF & photo reading': 'Lecture de PDF et photos',
    'Scans and phone photos read by AI; you confirm every value.':
        "Scans et photos de téléphone lus par l'IA ; vous confirmez chaque valeur.",
    'Email + phone approval': 'E-mail + validation par téléphone',
    'A décompte sent by email is checked; approve on your phone.':
        'Un décompte envoyé par e-mail est contrôlé ; validez sur votre téléphone.',
    'README (local demo)': 'README (démo locale)', 'Price list (BPU)': 'Bordereau des prix (BPU)',
    'Every line checked against the contract unit prices and quantities.':
        'Chaque ligne comparée aux prix unitaires et aux quantités du marché.',
    'Billed vs built': 'Facturé ou construit ?',
    'Site photos compared with billed quantities: "check this zone".':
        'Photos de chantier comparées aux quantités facturées : « à vérifier sur site ».',
    'Prices across projects and a 0–100 contractor risk score.':
        'Prix entre projets et un score de risque de 0 à 100 par entreprise.',
    'Business plan (PDF)': 'Business plan (PDF)', 'Pitch deck (PDF)': 'Présentation (PDF)', 'Source code': 'Code source',
    # tables
    'Status': 'Statut', 'Difference DH': 'Écart DH', 'Evidence': 'Preuve', 'Field': 'Champ', 'Value DH': 'Valeur DH',
    'Cell': 'Cellule', 'Source': 'Source', 'Uncertain': 'Incertain', 'yes': 'oui', 'no': 'non', 'not found': 'non trouvée',
    '⚠️ WARNING': '⚠️ ATTENTION', '⚠️ REVIEW': '⚠️ À REVOIR', '⏭️ SKIPPED': '⏭️ NON VÉRIFIÉ',
    'REVIEW REQUIRED': 'À REVOIR', 'MISSING DATA': 'DONNÉES MANQUANTES', 'INCOMPLETE / REVIEW REQUIRED': 'INCOMPLET / À REVOIR',
    'works of month HT': 'travaux du mois HT', 'previous cumulative HT': 'cumul précédent HT', 'cumulative HT': 'cumul HT',
    'retention': 'retenue', 'net HT': 'net HT', 'VAT': 'TVA', 'total TTC': 'total TTC',
    'fixed layout': 'modèle standard', 'found by AI': "trouvé par l'IA", 'edited by reviewer': 'corrigé par vous',
    'PDF text (AI located)': "texte du PDF (repéré par l'IA)", 'read by AI from image': "lu par l'IA sur l'image",
    'Row': 'Ligne', 'Code': 'Code', 'Designation': 'Désignation', 'Qty month': 'Qté du mois', 'Qty cumulative': 'Qté cumulée',
    'Contract qty': 'Qté du marché', 'Billed price': 'Prix facturé', 'BPU price': 'Prix BPU', 'unreadable': 'illisible',
    'not in BPU': 'absent du BPU', 'over contract qty': 'au-dessus du marché', 'not matched': 'non associée',
    'no reading': 'pas de lecture', 'check this zone': 'à vérifier sur site', 'Item': 'Ouvrage', 'Billed': 'Facturé',
    'AI saw': "Vu par l'IA", 'Photo': 'Photo',
    'Road excavation': 'Terrassement de route', 'Road foundation layer': 'Couche de fondation',
    'Asphalt surfacing': 'Revêtement en enrobé', 'Stormwater pipes': "Conduites d'eaux pluviales",
    'Drainage manholes': "Regards d'assainissement", 'Wastewater pipes': "Conduites d'eaux usées",
    'Inspection chambers': 'Regards de visite', 'Concrete kerbs': 'Bordures en béton',
    # history and audit trail
    'File': 'Fichier', 'Date/time': 'Date/heure', 'Date/time (UTC)': 'Date/heure (UTC)', 'AI used': 'IA utilisée',
    'Decision': 'Décision', 'Approved': 'Validé', 'Rejected': 'Refusé', 'AI-drafted memo': "Note écrite par l'IA",
    'Problems flagged': 'Problèmes signalés', 'Runs saved': 'Contrôles enregistrés', 'Memos approved': 'Notes validées',
    'Memos rejected': 'Notes refusées', '📚 Public history (synthetic examples only)': '📚 Historique public (exemples fictifs seulement)',
    'Public history not configured.': 'Historique public non configuré.',
    'Public history is temporarily unavailable.': "L'historique public est momentanément indisponible.",
    'Uploads are never saved to the public history.': "Vos fichiers ne sont jamais enregistrés dans l'historique public.",
    'Edited values are not added to the public history.': "Les valeurs corrigées ne sont pas ajoutées à l'historique public.",
    'Not added to the public history: this file and language were already saved in this session.':
        "Pas ajouté à l'historique public : ce fichier et cette langue y sont déjà pour cette session.",
    'Not added to the public history (session limit).': "Pas ajouté à l'historique public (limite de la session).",
    'Not added to the public history (duplicate or daily limit).': "Pas ajouté à l'historique public (doublon ou limite du jour).",
    'Not saved to the public history (database busy) — click again in a minute.':
        "Pas enregistré dans l'historique public (base occupée) — cliquez à nouveau dans une minute.",
    'Added to the public history.': "Ajouté à l'historique public.",
    'Only Approve/Reject decisions on the bundled synthetic examples are saved. Uploads and visitor-typed text are never stored.':
        "Seules les décisions sur les exemples fictifs fournis sont enregistrées. Vos fichiers et vos textes ne sont jamais gardés.",
    # reading a document
    'Saved AI answer for this example (AI offline right now)': "Réponse de l'IA enregistrée pour cet exemple (IA hors ligne en ce moment)",
    'In this public demo, PDF and photo reading (AI) runs only on the built-in examples: try ▶ PDF or ▶ Phone photo above, or upload an .xlsx.':
        "Dans cette démo publique, la lecture de PDF et de photos (IA) marche seulement sur les exemples fournis : essayez ▶ PDF ou ▶ Photo de téléphone ci-dessus, ou déposez un .xlsx.",
    'AI is offline (template mode). PDF and photo reading needs AI; upload an .xlsx instead.':
        "L'IA est hors ligne. La lecture de PDF et de photos en a besoin ; déposez plutôt un .xlsx.",
    'AI reading is unavailable right now (quota or network). Try again in a new session.':
        "La lecture par l'IA est indisponible en ce moment (quota ou réseau). Réessayez dans une nouvelle session.",
    'Layout not supported by the fixed reader. In this public demo, AI reading is kept for the built-in examples: try ▶ New layout above, or upload a standard-layout décompte.':
        "Modèle non reconnu par le lecteur standard. Dans cette démo publique, la lecture par l'IA est réservée aux exemples fournis : essayez ▶ Autre modèle ci-dessus, ou déposez un décompte au modèle standard.",
    'Layout not supported by the fixed reader, and AI is offline (template mode). Use a standard-layout décompte.':
        "Modèle non reconnu par le lecteur standard, et l'IA est hors ligne. Utilisez un décompte au modèle standard.",
    'Unsupported file. Upload an .xlsx, .pdf, .jpg or .png décompte.': 'Fichier non accepté. Déposez un décompte .xlsx, .pdf, .jpg ou .png.',
    'This file is larger than 2 MB. The AI Controller accepts files up to 2 MB.': "Ce fichier dépasse 2 Mo. L'AI Controller accepte les fichiers jusqu'à 2 Mo.",
    'This photo is larger than 5 MB. The AI Controller accepts photos up to 5 MB.': "Cette photo dépasse 5 Mo. L'AI Controller accepte les photos jusqu'à 5 Mo.",
    'This PDF is larger than 2 MB. The AI Controller accepts PDFs up to 2 MB.': "Ce PDF dépasse 2 Mo. L'AI Controller accepte les PDF jusqu'à 2 Mo.",
    'This PDF cannot be opened. It may be damaged.': 'Ce PDF ne peut pas être ouvert. Il est peut-être abîmé.',
    'This PDF is protected by a password. Upload an unprotected copy.': 'Ce PDF est protégé par un mot de passe. Déposez une copie sans protection.',
    'This PDF has no pages.': "Ce PDF n'a aucune page.",
    'Workbook must be nonempty and no larger than 10 MiB.': 'Le fichier Excel ne doit pas être vide ni dépasser 10 Mo.',
    'Workbook contains too many or duplicate ZIP entries.': 'Le fichier Excel contient trop de parties ou des doublons.',
    'Expanded workbook exceeds the 50 MiB limit.': 'Le fichier Excel décompressé dépasse 50 Mo.',
    'Encrypted workbooks are unsupported.': 'Les fichiers Excel protégés ne sont pas acceptés.',
    'Macro-enabled workbooks are unsupported.': 'Les fichiers Excel avec macros ne sont pas acceptés.',
    'File is not a supported XLSX workbook.': "Ce fichier n'est pas un fichier XLSX accepté.",
    'File is not a valid XLSX workbook.': "Ce fichier n'est pas un fichier XLSX valide.",
    'Cannot parse workbook. Check its format and XML content.': 'Impossible de lire ce fichier Excel. Vérifiez son format.',
    'Workbook exceeds the 20-worksheet limit.': 'Le fichier Excel dépasse 20 feuilles.',
    'Worksheet exceeds the 10,000-row or 200-column limit.': 'La feuille dépasse 10 000 lignes ou 200 colonnes.',
    'Selected worksheet does not exist.': "La feuille choisie n'existe pas.",
    'Invalid statement number.': 'Numéro de décompte invalide.',
    'Statement number must be an integer from 1 to 10000.': 'Le numéro de décompte doit être un entier de 1 à 10000.',
    'Statement number must be from 1 to 10000.': 'Le numéro de décompte doit être entre 1 et 10000.',
    'Filename exceeds the 240-character limit.': 'Le nom du fichier dépasse 240 caractères.',
    'Statement number conflicts with the source heading.': 'Le numéro de décompte ne correspond pas au titre du document.',
    'Project identifier exceeds the supported length.': 'Le nom du projet est trop long.',
    'Select exactly one supported DP summary worksheet; none or several were found.':
        'Il faut une seule feuille de résumé DP reconnue ; aucune ou plusieurs ont été trouvées.',
    'Unsupported statement layout on the selected worksheet.': 'Modèle de décompte non reconnu sur la feuille choisie.',
    'Negative amounts/corrections require a separate policy and are unsupported by this demo.':
        'Les montants négatifs et les corrections ne sont pas pris en charge dans cette démo.',
    # old pages: arithmetic issues
    'Current cumulative HT does not equal previous cumulative HT plus works HT': "Le cumul HT n'est pas égal au cumul précédent HT plus les travaux HT",
    'Declared net HT does not reconcile with declared retention': 'Le net HT déclaré ne correspond pas à la retenue déclarée',
    'Declared TTC does not equal declared net HT plus VAT': "Le TTC déclaré n'est pas égal au net HT déclaré plus la TVA",
    'First statement has a nonzero opening balance': 'Le premier décompte a un solde de départ non nul',
    'Previous cumulative HT is missing': 'Le cumul précédent HT manque',
    'source statement number is missing; filename alone is not authoritative.': 'le numéro de décompte manque ; le nom du fichier ne suffit pas.',
    'filename number conflicts with the source statement number.': 'le numéro du fichier ne correspond pas au numéro du décompte.',
    'source project identifier is missing.': 'le nom du projet manque.',
    'cannot process this workbook; verify its structure.': 'impossible de traiter ce fichier ; vérifiez sa structure.',
    'Statements belong to different projects; continuity cannot be confirmed.':
        'Les décomptes viennent de projets différents ; la continuité ne peut pas être confirmée.',
    'At least two consecutive, uniquely identified statements are required for continuity.':
        'Il faut au moins deux décomptes qui se suivent, avec des numéros différents, pour vérifier la continuité.',
    'One or more statements have incomplete data or require review.': 'Au moins un décompte est incomplet ou à revoir.',
    'One or more continuity comparisons have missing data or discrepancies.': 'Au moins une comparaison de continuité a un écart ou des données manquantes.',
    'Illustrative manual review flag; supporting technical evidence not provided.':
        'Exemple de signalement manuel ; justificatif technique non fourni.',
    'Negative quantity': 'Quantité négative',
    'Cumulative quantity does not equal previous plus current': "La quantité cumulée n'est pas égale à la précédente plus celle du mois",
    'Cumulative quantity exceeds contract quantity': 'La quantité cumulée dépasse celle du marché',
    'Unknown demo report.': 'Rapport inconnu.', 'Source data or financial rules changed; regenerate the demo reports.':
        'Les données ou les règles ont changé ; il faut recréer les rapports.',
    'Report integrity check failed; regenerate the demo reports.': "Le contrôle d'intégrité du rapport a échoué ; il faut recréer les rapports.",
    'Demo report or provenance is missing/invalid. Run python -m scripts.reports.': 'Rapport manquant ou invalide. Lancez python -m scripts.reports.',
    'Report is empty or its required columns are missing.': 'Le rapport est vide ou des colonnes manquent.',
    # old pages: names
    'The first version of the project: saved reports for 4 synthetic décomptes (D1–D4).':
        'La première version du projet : rapports enregistrés pour 4 décomptes fictifs (D1–D4).',
    'Continuity between décomptes, and retention / VAT / total (TTC) arithmetic.': 'Continuité entre décomptes, et calculs de retenue / TVA / total (TTC).',
    'Quantities on décompte D4 compared with D3 and with the contract quantities.': 'Quantités du décompte D4 comparées à D3 et aux quantités du marché.',
    'Upload synthetic Excel décomptes and check their arithmetic in Python.': 'Déposez des décomptes Excel fictifs et vérifiez leurs calculs en Python.',
    'Download the saved Excel reports. Each file is checked against its manifest first.':
        "Téléchargez les rapports Excel enregistrés. Chaque fichier est d'abord vérifié. Leur contenu est en anglais.",
    'Consolidated Financial Audit': 'Audit financier complet', 'Financial Calculation Verification': 'Vérification des calculs',
    'Retention, VAT and TTC Audit': 'Audit retenue, TVA et TTC', 'Technical Quantity Audit': 'Audit des quantités',
    'Cumulative HT': 'Cumul HT', 'Previous cumulative HT': 'Cumul précédent HT', 'Works this month HT': 'Travaux du mois HT',
    'Works HT': 'Travaux HT', 'Retention (computed)': 'Retenue (calculée)', 'Retention (stated)': 'Retenue (déclarée)',
    'Net HT (computed)': 'Net HT (calculé)', 'Net HT (stated)': 'Net HT (déclaré)', 'VAT (computed)': 'TVA (calculée)',
    'VAT (stated)': 'TVA (déclarée)', 'TTC (computed)': 'TTC (calculé)', 'TTC (stated)': 'TTC (déclaré)',
    'Largest difference DH': 'Plus grand écart DH', 'Category': 'Catégorie', 'Unit': 'Unité', 'Previous qty': 'Qté précédente',
    'This month qty': 'Qté du mois', 'Cumulative qty': 'Qté cumulée', 'Why flagged': 'Pourquoi signalé', 'Reviewer note': 'Note du contrôleur',
    'Stated previous HT': 'Précédent HT déclaré', 'Declared previous HT': 'Précédent HT déclaré', 'Expected previous HT': 'Précédent HT attendu',
    'Comparison': 'Comparaison', 'Project': 'Projet', 'Statement number': 'Numéro de décompte', 'Statement': 'Décompte',
    'Retention': 'Retenue', 'Net HT': 'Net HT', 'TTC': 'TTC', 'Maximum difference': 'Plus grand écart',
    'Validation issues': 'Problèmes', 'Rule version': 'Version des règles', 'Source worksheet': 'Feuille source',
    'Source cells': 'Cellules source', 'Source file': 'Fichier source', 'Expected Retention': 'Retenue attendue', 'Source SHA256': 'Empreinte SHA256',
    'Opening balance note': 'Note sur le solde de départ',
    'Blank opening balance treated as zero for statement 1': 'Solde de départ vide, compté comme zéro pour le décompte 1',
    'Expected Net HT': 'Net HT attendu', 'Expected VAT': 'TVA attendue', 'Expected TTC': 'TTC attendu',
    'Synthetic demonstration assumptions — not a contractual or tax opinion': "Hypothèses fictives de démonstration — pas un avis contractuel ou fiscal",
    # portfolio
    'No other issue found': 'Aucun autre problème', 'No issue found': 'Aucun problème', 'Contractor': 'Entreprise', 'Score': 'Score', 'Band': 'Niveau', 'Main reason': 'Raison principale', 'Also': 'Aussi',
    'Low': 'Faible', 'Medium': 'Moyen', 'High': 'Élevé', 'Median': 'Médiane', 'm (linear)': 'ml', 'unit': 'unité',
    'Synthetic portfolio — generated, not real': 'Portefeuille fictif — généré, pas réel',
}

PATTERNS = [(re.compile(pattern), french) for pattern, french in (
    (r'(\d+) of (\d+) statements need review', r'\1 décomptes sur \2 à revoir'),
    (r'1 statement number never sent', '1 numéro de décompte jamais envoyé'),
    (r'(\d+) statement numbers never sent', r'\1 numéros de décompte jamais envoyés'),
    (r'(\d+) of (\d+) prices over (\d+)% above median', r'\1 prix sur \2 à plus de \3 % au-dessus de la médiane'),
    (r'Median approval ([\d.]+) days \(target (\d+)\)', r'Validation médiane : \1 jours (objectif \2)'),
    (r'(.+) \(fictional\)', r'\1 (fictif)'),
    (r'planted statement errors caught, in (\d+) synthetic statements', r'erreurs cachées exprès, trouvées dans \1 décomptes fictifs'),
    (r'false alarms on the (\d+) clean statements', r'fausse alerte sur les \1 décomptes corrects'),
    (r'false alarms on the (\d+) clean statements \((\d+) extra flags? right after a planted error, as expected\)',
     r'fausse alerte sur les \1 décomptes corrects (\2 signal de plus juste après une erreur cachée, comme prévu)'),
    (r'AI limit reached for this session \((\d+) calls\)\. Use an? .*', r"Limite de l'IA atteinte pour cette session (\1 appels). Utilisez un décompte Excel au modèle standard."),
    (r'This PDF has (\d+) pages\. The AI Controller reads PDFs of up to (\d+) pages\.', r"Ce PDF a \1 pages. L'AI Controller lit les PDF jusqu'à \2 pages."),
    (r'(.+!\w+): missing or invalid amount\..*', r'\1 : montant manquant ou invalide.'),
    (r'(.+) differs from the configured rule', r'\1 ne respecte pas la règle de la démo'),
    (r'Duplicate statement numbers: (.+)', r'Numéros de décompte en double : \1'),
    (r'Missing intermediate statements between (D\d+) and (D\d+)\.', r'Il manque des décomptes entre \1 et \2.'),
    (r'Only the first (\d+) photos are checked; (\d+) ignored\.', r'Seules les \1 premières photos sont vérifiées ; \2 ignorées.'),
    (r'(.+): larger than 5 MB, skipped\.', r'\1 : plus de 5 Mo, ignorée.'),
    (r'(.+): not a readable image, skipped\.', r'\1 : image illisible, ignorée.'),
    (r'(.+): only JPG and PNG photos are accepted, skipped\.', r'\1 : seules les photos JPG et PNG sont acceptées, ignorée.'),
)]


def default_language(locale):
    """French for French and Arabic browsers (common in Morocco), English for everyone else."""
    return 'Français' if (locale or '').lower()[:2] in ('fr', 'ar') else 'English'


def choose_language():
    choice = st.segmented_control('Language / Langue', list(LANGUAGES), default=default_language(st.context.locale),
                                  required=True, key='language', label_visibility='collapsed', bind='query-params')
    st.session_state['lang'] = LANGUAGES.get(choice, 'en')


def current():
    return st.session_state.get('lang', 'en')


def t(en, fr=None):
    """The French text when French is chosen: the one given here, else from WORDS or PATTERNS, else the English."""
    if current() != 'fr':
        return en
    if fr is not None:
        return fr
    if en in WORDS:
        return WORDS[en]
    for pattern, french in PATTERNS:
        match = pattern.fullmatch(en)
        if match:
            return re.sub(r'(?<=\d)\.(?=\d)', ',', match.expand(french))
    return en


def message(text):
    """An error or a list of issues from the checks: 'file.xlsx: reason' and 'issue; issue' are translated by part."""
    text = str(text)
    if t(text) != text:
        return t(text)
    if '; ' in text:
        parts = text.split('; ')
        if any(t(p) != p for p in parts):
            return ' ; '.join(t(p) for p in parts)
    head, colon, tail = text.partition(': ')
    return f'{head} : {t(tail)}' if colon and t(tail) != tail else text


def num(text):
    """'12,300.00' -> '12 300,00' in French."""
    return text.replace(',', '\u202f').replace('.', ',') if current() == 'fr' else text


def title_of(finding):
    return _label(finding, current())


def evidence_of(finding):
    return _evidence(finding, current())


def column(name):
    """A column name; 'Check' is a verb on the Home page and a noun above a table."""
    return t(name, 'Contrôle') if name == 'Check' else t(name)


def table(frame):
    """Column names and known words in the cells, in the chosen language."""
    if current() != 'fr':
        return frame
    return frame.map(lambda v: message(v) if isinstance(v, str) else v).rename(columns=column)


def columns(config):
    return {column(name): value for name, value in config.items()}


