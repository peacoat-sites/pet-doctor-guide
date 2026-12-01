"""Adverse event reports for common dog and cat medicines from openFDA (FDA CVM). Writes data/pet_drug_reports.json.
Usage: python pipeline/data_pet_drugs.py"""
import json, re, time, urllib.error, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

API = 'https://api.fda.gov/animalandveterinary/event.json?'
H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'Accept': 'application/json'}
DRUGS = [('fluralaner', 'Fluralaner', 'Bravecto', 'Fleas and ticks'), ('afoxolaner', 'Afoxolaner', 'NexGard', 'Fleas and ticks'),
         ('sarolaner', 'Sarolaner', 'Simparica, Simparica Trio, Revolution Plus', 'Fleas and ticks'), ('lotilaner', 'Lotilaner', 'Credelio', 'Fleas and ticks'),
         ('spinosad', 'Spinosad', 'Comfortis, Trifexis', 'Fleas'), ('nitenpyram', 'Nitenpyram', 'Capstar', 'Fleas'),
         ('selamectin', 'Selamectin', 'Revolution', 'Fleas, heartworm'), ('milbemycin', 'Milbemycin oxime', 'Interceptor, Sentinel, Trifexis', 'Heartworm, worms'),
         ('ivermectin', 'Ivermectin', 'Heartgard', 'Heartworm'), ('moxidectin', 'Moxidectin', 'ProHeart, Simparica Trio, Advantage Multi', 'Heartworm'),
         ('melarsomine', 'Melarsomine', 'Immiticide', 'Heartworm treatment'), ('carprofen', 'Carprofen', 'Rimadyl', 'Pain and arthritis'),
         ('meloxicam', 'Meloxicam', 'Metacam', 'Pain and arthritis'), ('deracoxib', 'Deracoxib', 'Deramaxx', 'Pain and arthritis'),
         ('grapiprant', 'Grapiprant', 'Galliprant', 'Arthritis pain'), ('bedinvetmab', 'Bedinvetmab', 'Librela', 'Arthritis pain (dogs)'),
         ('frunevetmab', 'Frunevetmab', 'Solensia', 'Arthritis pain (cats)'), ('oclacitinib', 'Oclacitinib', 'Apoquel', 'Itching and allergies'),
         ('ilunocitinib', 'Ilunocitinib', 'Zenrelia', 'Itching and allergies'), ('cyclosporine', 'Cyclosporine', 'Atopica', 'Allergies, immune disease'),
         ('trilostane', 'Trilostane', 'Vetoryl', "Cushing's disease"), ('maropitant', 'Maropitant', 'Cerenia', 'Vomiting, motion sickness'),
         ('phenylpropanolamine', 'Phenylpropanolamine', 'Proin', 'Urinary incontinence'), ('praziquantel', 'Praziquantel', 'Drontal, Interceptor Plus', 'Tapeworms')]
ISOX = ['fluralaner', 'afoxolaner', 'sarolaner', 'lotilaner']
PLAIN = {'emesis (multiple)': 'vomiting', 'vomiting': 'vomiting', 'diarrhoea': 'diarrhea', 'not eating': 'loss of appetite', 'decreased appetite': 'loss of appetite',
         'anorexia': 'loss of appetite', 'seizure': 'seizures', 'ataxia': 'loss of coordination', 'polydipsia': 'excessive thirst', 'polyuria': 'excessive urination',
         'pruritus': 'itching', 'behavioural disorder': 'behavior changes', 'muscle tremor': 'tremors', 'trembling': 'tremors', 'shaking': 'shaking', 'lethargy': 'lethargy',
         'hypersalivation': 'drooling', 'erythema': 'skin redness', 'application site hair loss': 'hair loss where applied', 'alopecia': 'hair loss',
         'elevated alanine aminotransferase (alt)': 'raised liver enzymes', 'elevated liver enzymes': 'raised liver enzymes', 'limb weakness': 'leg weakness',
         'urinary incontinence': 'urinary incontinence', 'hyperactivity': 'hyperactivity', 'weakness': 'weakness', 'panting': 'panting', 'restlessness': 'restlessness', 'hyperkalaemia': 'high potassium', 'hypokalaemia': 'low potassium', 'hypoadrenocorticism': "Addison's disease"}
SKIP = re.compile(r'efficacy|death|euthan|error|container|underfill|leak|tablets?,|overdose|misuse|administ|inappropriate|off.?label|no clinical|abnormal test|product|packag|accidental|ineffective', re.I)
today = date.today()
END = today.year - 1 if today.month >= 6 else today.year - 2
START = END - 4
RNG = f'original_receive_date:[{START}0101 TO {END}1231]'


def call(q):
    for i in range(4):
        try:
            time.sleep(0.35)
            return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=H), timeout=90).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            time.sleep(5 * (i + 1))
    raise RuntimeError(q)


def total(s):
    return call({'search': s, 'limit': 1}).get('meta', {}).get('results', {}).get('total', 0)


def plain(t):
    t = re.sub(r'\s*\(see also.*', '', t).strip()
    t = re.sub(r'\s+NOS$', '', t, flags=re.I)
    lo = t.lower()
    if lo.startswith(('application site alopecia', 'application site hair loss')):
        return 'hair loss where applied'
    if lo.startswith('application site'):
        return 'skin reaction where applied'
    if lo.startswith('injection site'):
        return 'injection site reaction'
    return PLAIN.get(lo, lo)


ING = lambda k: f'drug.active_ingredients.name:"{k}"'
PETS = '(animal.species:"Dog" OR animal.species:"Cat")'
ALL = total(f'{RNG} AND {PETS}')
DOGS = total(f'{RNG} AND animal.species:"Dog"')
rows = []
for key, generic, brand, use in DRUGS:
    base = f'{ING(key)} AND {RNG} AND {PETS}'
    n = total(base)
    if n < 200:
        print('skip', key, n); continue
    dogs, cats = total(f'{ING(key)} AND {RNG} AND animal.species:"Dog"'), total(f'{ING(key)} AND {RNG} AND animal.species:"Cat"')
    died = total(f'{base} AND (outcome.medical_status:"Died" OR outcome.medical_status:"Euthanized")')
    noeff = total(f'{base} AND reaction.veddra_term_name:efficacy')
    seen, signs = set(), []
    for x in call({'search': base, 'count': 'reaction.veddra_term_name.exact', 'limit': 30}).get('results', []):
        if SKIP.search(x['term']):
            continue
        p = plain(x['term'])
        if p not in seen:
            seen.add(p); signs.append(p)
    rows.append(dict(key=key, generic=generic, brand=brand, use=use, n=n, dogs=dogs, cats=cats, died=died / n, noeff=noeff / n, signs=signs[:3]))
    print(key, n, dogs, cats, f'{died / n:.0%}', f'{noeff / n:.0%}', signs[:3])
rows.sort(key=lambda r: -r['n'])
iso = ' OR '.join(ING(k) for k in ISOX)
iso_n = total(f'({iso}) AND {RNG} AND {PETS}')
iso_s = total(f'({iso}) AND {RNG} AND {PETS} AND reaction.veddra_term_name:seizure')
all_s = total(f'{RNG} AND {PETS} AND reaction.veddra_term_name:seizure')
pct = lambda x: f'{x * 100:.0f}%'
para = sorted([r for r in rows if re.search('flea|heartworm|worm', r['use'], re.I) and 'treatment' not in r['use']], key=lambda r: -r['noeff'])
fatal = sorted([r for r in rows if r['n'] >= 1000], key=lambda r: -r['died'])[:3]
nm = lambda r: r['generic'].split()[0].lower()
and_ = lambda xs: ', '.join(xs[:-1]) + ' and ' + xs[-1] if len(xs) > 1 else xs[0]
findings = [
    f"FDA received {ALL:,} adverse event reports for dogs and cats from {START} through {END}; {pct(DOGS / ALL)} involved dogs.",
    f"The most-reported medicines on our list were {and_([nm(r) + ' (' + format(r['n'], ',') + ')' for r in rows[:3]])}. High counts mostly reflect how many pets take a drug, not how risky it is.",
    f"Many reports are about a product not working rather than a side effect: lack of effect was reported in {pct(para[0]['noeff'])} of reports for {nm(para[0])} and {pct(para[1]['noeff'])} for {nm(para[1])}.",
    f"Seizures appeared in {iso_s / iso_n * 100:.1f}% of reports for the isoxazoline flea and tick drugs (fluralaner, afoxolaner, sarolaner and lotilaner), compared with {all_s / ALL * 100:.1f}% of all dog and cat reports. In 2018 FDA asked the makers of this drug class to add neurologic warnings to their labels.",
    f"Reports ending in death or euthanasia were most common for {and_([nm(r) + ' at ' + pct(r['died']) for r in fatal])}, a share that also reflects how old or sick the treated animals tend to be.",
]
out = {
    'title': f'Pet Medication Side Effect Reports to FDA, {START}-{END}',
    'as_of': f'openFDA animal adverse event reports received {START}-{END}, retrieved {today.isoformat()}',
    'source': "U.S. Food and Drug Administration, Center for Veterinary Medicine adverse event reports (openFDA)",
    'source_url': 'https://open.fda.gov/apis/animalandveterinary/event/',
    'findings': findings,
    'bars': {'title': f'Dog and cat adverse event reports by medicine, {START}-{END}', 'items': [{'label': r['generic'].split()[0], 'value': r['n'], 'display': f"{r['n']:,}"} for r in rows[:12]]},
    'note': ('Counts are adverse event reports received by FDA that list the active ingredient for a dog or cat, including reports where other drugs were also given. A report means someone saw a problem after a pet received the drug; '
             'it does not prove the drug caused it, and report counts are not rates because FDA does not publish how many pets take each drug. Lack of effect is the share of reports saying the product did not work. '
             'Died or euthanized is the share of reports with that outcome for at least one animal. Brand names are examples and may include combination products. '
             'Topical flea and tick products such as Frontline and Seresto collars are regulated by the EPA, and vaccines and some biologics such as Cytopoint by USDA, so most of their reports are not in this FDA database.'),
    'search_placeholder': 'Search a medicine or brand…',
    'columns': [{'key': 'drug', 'label': 'Medicine', 'primary': True}, {'key': 'brand', 'label': 'Brand examples'}, {'key': 'use', 'label': 'Used for'},
                {'key': 'n', 'label': 'Reports'}, {'key': 'dogs', 'label': 'Dogs'}, {'key': 'cats', 'label': 'Cats'},
                {'key': 'noeff', 'label': 'Lack of effect'}, {'key': 'died', 'label': 'Died or euthanized'}, {'key': 'signs', 'label': 'Most reported signs', 'wide': True}],
    'rows': [{'drug': r['generic'], 'brand': r['brand'], 'use': r['use'], 'n': f"{r['n']:,}", 'dogs': f"{r['dogs']:,}", 'cats': f"{r['cats']:,}",
              'noeff': pct(r['noeff']), 'died': pct(r['died']), 'signs': ', '.join(r['signs'])} for r in rows],
}
Path('data/pet_drug_reports.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print('\n'.join(findings)); print(len(rows), 'drugs')
