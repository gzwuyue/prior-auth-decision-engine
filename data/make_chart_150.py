"""Builds PA-5001: a 150+ page SYNTHETIC EMR chart export (text-layer PDF) for a biologic prior authorization.

Everything is fictional: patient, clinicians, dates, results. No real PHI. The drug is not named.

The chart is a seven-year record for a member with plaque psoriasis, exported the way an EMR does it: running
header and footer on every page, an encounter index, then notes in date order. The decisive facts sit on a few
pages among a hundred of comorbidity visits, lab flowsheets, pharmacy fills and portal messages. It is built to
defeat a reader that matches keywords or takes the first value it sees:
  * Severity: BSA 18% and PASI 16.4 at diagnosis, 3-4% while treatment worked, 14% and PASI 15.2 now.
  * TB test: negative (2023), indeterminate (2025), negative again (2026-03-04); only the last is within 12 months.
  * Methotrexate: a 4-week 7.5 mg start (too short), then 15 mg weekly stopped at 11 weeks for liver enzymes.
  * A voided draft order at 300 mg sits beside the signed 150 mg order. Adalimumab and a basal cell carcinoma are in
    the history but neither is a current concurrent biologic or an active malignancy; a bronchitis in August 2026
    is resolved by October. Cyclosporine was never tried; acitretin is never mentioned.
Gold labels and evidence pages are written next to the record.

    python data/make_chart_150.py     # writes data/long_cases/PA-5001.pdf and merges PA-5001 into requests.jsonl
"""
from __future__ import annotations

import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
OUT = HERE / "long_cases"

PATIENT = "WHITFIELD, DANA R"
MRN = "0048213"
MEMBER = "M-72618"
PROVIDER = "Lakeshore Dermatology Associates"
DERM = "Priya Raman, MD (Dermatology)"
PCP = "Marcus Ellery, MD (Internal Medicine)"
END_DATE = "2026-10-05"


@dataclass
class Page:
    date: str
    title: str
    body: str
    font: str = "helv"
    facts: dict = field(default_factory=dict)  # criterion id -> verbatim quote that must appear on this page

    def text(self) -> str:
        return f"{self.title}\nDate of service: {self.date}\n\n{self.body.strip()}"


# --------------------------------------------------------------------------- the decisive and near-decisive pages

def derm(date, bsa, pasi, dlqi, interval, exam_extra, plan, facts=None) -> Page:
    body = f"""Provider: {DERM}    Location: Lakeshore Dermatology Associates, Suite 410

Interval history: {interval}

Review of systems: Constitutional: no fever, chills or weight change. Musculoskeletal: morning stiffness under 10 minutes,
no swollen joints. Skin: as below. All other systems reviewed and negative except as noted.

Examination: BSA: {bsa}%. PASI: {pasi}. DLQI: {dlqi}.
{exam_extra}

Assessment and plan: {plan}

Counseling: sun protection, moisturizer use after bathing, limiting alcohol, and reporting new joint pain. The patient
verbalized understanding. Return in 12 weeks or sooner for worsening.
"""
    return Page(date, "DERMATOLOGY PROGRESS NOTE", body, facts=facts or {})


def key_pages() -> list[Page]:
    P: list[Page] = []
    P.append(derm("2019-03-12", 18, 16.4, 15,
        "New patient, referred by primary care for a 14-month history of scaly plaques on the elbows, knees, trunk and scalp.",
        "Trunk, extensor limbs and scalp with thick silvery plaques. Scalp: involvement with significant scaling. Nails: pitting of 6 of 10 fingernails.",
        "Chronic plaque psoriasis, moderate to severe. Punch biopsy of a plaque on the left thigh sent today. Start clobetasol 0.05% ointment twice daily to the body with calcipotriene 0.005% ointment on weekends, 12-week course, and a medicated scalp solution.",
        {"DX_CONFIRMED": "Chronic plaque psoriasis, moderate to severe"}))
    P.append(Page("2019-03-19", "SURGICAL PATHOLOGY REPORT", """Specimen: punch biopsy, left thigh. Ordering provider: Priya Raman, MD.
Final diagnosis: Skin, left thigh: psoriasiform dermatitis with parakeratosis, regular acanthosis, thinning of the suprapapillary
plates and neutrophils in the stratum corneum (Munro microabscesses). Findings are consistent with psoriasis vulgaris.
Special stains: PAS negative for fungal organisms.
Pathologist: Helen Okafor, MD."""))
    P.append(derm("2019-04-23", 9, 8.1, 9,
        "Six weeks into the topical regimen, using clobetasol twice daily as directed. Some thinning of plaques on the arms.",
        "Plaques on the trunk are thinner. Scalp still scaling. Nails unchanged.",
        "Partial early response at week 6. Continue clobetasol and calcipotriene, recheck at week 12."))
    P.append(derm("2019-06-04", 15, 13.8, 14,
        "Completed 12 weeks of clobetasol 0.05% ointment twice daily with calcipotriene on weekends. Plaques thickened again over the last three weeks.",
        "Plaques on the elbows, knees and trunk have recurred. Scalp and nails unchanged.",
        "Inadequate response to 12 consecutive weeks of high-potency topical corticosteroid with a vitamin D analogue. Topical therapy has failed. Discuss phototherapy.",
        {"TOPICAL_FAIL": "Inadequate response to 12 consecutive weeks of high-potency topical corticosteroid"}))
    P.append(derm("2019-12-10", 13, 11.2, 12,
        "Plaques persist. Travel to the clinic for light treatment has been arranged through the hospital phototherapy unit.",
        "Plaques on the trunk and legs. Scalp scaling moderate.",
        "Refer to phototherapy for narrowband UVB three times weekly. Baseline minimal erythema dose established."))
    P.append(Page("2020-05-14", "PHOTOTHERAPY COURSE SUMMARY", """Narrowband UVB (NB-UVB) phototherapy, hospital phototherapy unit. Course dates 2020-01-14 to 2020-05-14.
Completed 36 NB-UVB sessions at three sessions per week, dose escalated from 400 to 2100 mJ/cm2 per protocol.
Response at end of course: BSA 4%, PASI 3.1. Good response during treatment; no burns.
The patient was told to expect relapse within months after stopping and to return if plaques recur.""",
        facts={"PHOTO_FAIL": "Completed 36 NB-UVB sessions"}))
    P.append(derm("2020-10-06", 12, 10.4, 11,
        "Off phototherapy for five months. Plaques returned on the trunk and legs over the last two months.",
        "Recurrent plaques on the trunk, extensors and scalp.",
        "Relapse within six months of finishing NB-UVB. Phototherapy has failed to maintain control. Discuss systemic options.",
        {"PHOTO_FAIL": "Relapse within six months of finishing NB-UVB"}))
    P.append(derm("2021-02-09", 14, 12.6, 13,
        "Disease active. Discussed methotrexate. Baseline labs reviewed: normal liver enzymes, normal blood counts.",
        "Plaques on the trunk, extensor limbs and scalp.",
        "Start methotrexate 7.5 mg once weekly with folic acid 1 mg daily for 4 weeks, then increase to 15 mg weekly if labs are stable."))
    P.append(derm("2021-03-05", 12, 10.9, 12,
        "Four weeks on methotrexate 7.5 mg weekly with no side effects and labs stable.",
        "Plaques slightly thinner.",
        "Increase methotrexate to 15 mg once weekly. Repeat liver enzymes and blood counts in 6 weeks."))
    P.append(Page("2021-05-20", "LABORATORY FLOWSHEET", """Collected 2021-05-20. Ordering provider: Priya Raman, MD.
Test                      Result      Reference       Flag
AST                       74 U/L      10-40           H
ALT                       98 U/L      7-40            H
Alkaline phosphatase      88 U/L      35-105
Total bilirubin           0.7 mg/dL   0.2-1.2
Albumin                   4.2 g/dL    3.5-5.0
WBC                       5.1 K/uL    4.0-11.0
Hemoglobin                13.4 g/dL   12.0-16.0
Platelets                 221 K/uL    150-400
Comment: ALT is 2.4 times the upper limit of normal.""", font="cour"))
    P.append(derm("2021-05-24", 11, 9.8, 11,
        "Eleven weeks on methotrexate 15 mg weekly. Liver enzymes were elevated on the last draw.",
        "Plaques partly improved but active.",
        "Methotrexate stopped today because of elevated liver enzymes (ALT 98, more than twice the upper limit of normal). Methotrexate not tolerated. Hold alcohol, repeat liver panel in 4 weeks.",
        {"MTX_FAIL": "Methotrexate stopped today because of elevated liver enzymes"}))
    P.append(Page("2022-06-08", "MOHS SURGERY OPERATIVE NOTE", """Procedure: Mohs micrographic surgery, left forearm. Diagnosis: basal cell carcinoma, nodular type, 0.8 cm.
Clear margins after one stage. Defect 1.4 cm repaired with a linear closure. No complications.
Surgeon: Anil Deshmukh, MD (Dermatologic Surgery). Follow-up skin checks every 6 months for 2 years, then yearly."""))
    P.append(derm("2023-02-14", 10, 8.7, 10,
        "Plaques active after nearly two years without systemic therapy. Reviewed options; the patient chose a TNF inhibitor.",
        "Plaques on the trunk and legs. Scalp moderate.",
        "Start adalimumab 40 mg subcutaneously every 2 weeks after loading. QuantiFERON obtained."))
    P.append(Page("2023-01-19", "LABORATORY REPORT: INFECTIOUS DISEASE SCREEN", """Collected 2023-01-19.
QuantiFERON-TB Gold Plus: NEGATIVE
Hepatitis B surface antigen: Non-reactive
Hepatitis C antibody: Non-reactive
Ordering provider: Priya Raman, MD.""", font="cour"))
    P.append(derm("2023-08-22", 3, 2.4, 3,
        "Six months on adalimumab with a very good response.",
        "Few residual plaques on the knees. Scalp clear.",
        "Continue adalimumab. Excellent response at 6 months."))
    P.append(derm("2024-01-18", 5, 4.0, 4,
        "The employer changed insurance plans and the new plan does not cover adalimumab without a new authorization.",
        "Scattered thin plaques.",
        "Adalimumab discontinued 2024-01-18 because of the plan change, not because of an adverse event. Bridge with topicals while the new plan's process is explored."))
    P.append(Page("2025-01-21", "LABORATORY REPORT: INFECTIOUS DISEASE SCREEN", """Collected 2025-01-21.
QuantiFERON-TB Gold Plus: INDETERMINATE (mitogen control low). Repeat testing recommended.
Ordering provider: Marcus Ellery, MD.""", font="cour"))
    P.append(derm("2025-02-18", 8, 6.9, 8,
        "Plaques gradually returning on topical therapy alone. The patient asks about restarting a systemic or biologic agent.",
        "Plaques on the trunk, elbows and knees.",
        "Cyclosporine was discussed: not trialed. It was not pursued because the patient prefers a biologic. No contraindication identified. Plan to document severity at the next flare.",
        {"CSA_FAIL": "Cyclosporine was discussed: not trialed"}))
    P.append(derm("2026-03-04", 14, 15.2, 14,
        "Flare over the last four months, worse on the trunk, legs and scalp. Itching disturbs sleep. Currently using topical therapy only.",
        "Thick plaques on the trunk and legs. Scalp: involvement with scaling and some hair loss. Nails: pitting and onycholysis of 8 of 10 fingernails.",
        "Chronic plaque psoriasis, moderate to severe, flaring off systemic therapy. Plan an IL-23 inhibitor. Screening labs drawn today: QuantiFERON, hepatitis B surface antigen and core antibody.",
        {"SEV_BSA": "BSA: 14%. PASI: 15.2", "SEV_PASI": "PASI: 15.2. DLQI: 14", "SEV_DLQI": "PASI: 15.2. DLQI: 14", "SEV_SPECIAL_SITE": "Nails: pitting and onycholysis"}))
    P.append(Page("2026-03-04", "LABORATORY REPORT: INFECTIOUS DISEASE SCREEN", """Collected 2026-03-04.
QuantiFERON-TB Gold Plus: NEGATIVE (nil 0.04, TB antigen 0.06 IU/mL, mitogen 8.9 IU/mL)
Hepatitis B surface antigen (HBsAg): Non-reactive
Hepatitis B core antibody, total: Non-reactive
Hepatitis C antibody: Non-reactive
Ordering provider: Priya Raman, MD.""", font="cour",
        facts={"TB_SCREEN": "QuantiFERON-TB Gold Plus: NEGATIVE (nil 0.04", "HBV_SCREEN": "Hepatitis B surface antigen (HBsAg): Non-reactive"}))
    P.append(Page("2026-08-14", "PRIMARY CARE VISIT: ACUTE ILLNESS", f"""Provider: {PCP}
Cough for 5 days with low-grade fever 100.4 F and sputum. Lungs: scattered rhonchi, no consolidation. SpO2 97%.
Assessment: acute bronchitis. Azithromycin 250 mg, 5-day course. Return if not improving in 7 days."""))
    P.append(Page("2026-09-22", "PRIMARY CARE VISIT: FOLLOW-UP", f"""Provider: {PCP}
Follow-up after acute bronchitis in August. Cough resolved, completed azithromycin, afebrile. Lungs clear on examination.
Blood pressure 126/78. Diabetes and hypertension stable. No active infection."""))
    P.append(Page("2026-09-28", "ORDER ENTRY: DRAFT (VOIDED)", f"""Draft order entered by clinic staff, voided 2026-09-30 as entered in error.
Medication: IL-23 inhibitor, 300 mg subcutaneous every 4 weeks. Quantity 3.
Voided by: {DERM}. Reason: dose does not match the labeled regimen. Replaced by the signed order dated 2026-10-05."""))
    P.append(derm("2026-10-01", 14, 15.0, 14,
        "Pre-treatment visit before starting the IL-23 inhibitor. Afebrile; the August bronchitis is resolved.",
        "Plaques unchanged from March. Skin check: no suspicious lesions; basal cell carcinoma of the left forearm treated by Mohs in 2022, no recurrence. "
        "No other history of malignancy. Current biologics: none. Adalimumab was discontinued on 2024-01-18. Afebrile, no active infection.",
        "Proceed with the prior-authorization request for the IL-23 inhibitor. Prescriber: Priya Raman, MD, dermatology.",
        {"NO_ACTIVE_INFECTION": "Afebrile, no active infection", "NO_ACTIVE_MALIGNANCY": "no recurrence",
         "NO_CONCURRENT_BIOLOGIC": "Current biologics: none", "CONTINUATION": "Current biologics: none", "DERM_PRESCRIBER": "Prescriber: Priya Raman, MD, dermatology"}))
    P.append(Page(END_DATE, "SIGNED ORDER AND LETTER OF MEDICAL NECESSITY", f"""Signed order, {END_DATE}. Prescriber: {DERM}.
Medication: IL-23 inhibitor (HCPCS J3590). Dose: 150 mg subcutaneously at week 0 and week 4, then every 12 weeks.
Quantity: one 150 mg unit per 84 days after loading. Site of care: self-administered at home.

To the utilization management team: Ms. Whitfield has moderate to severe chronic plaque psoriasis with BSA 14%, PASI 15.2 and
DLQI 14 despite topical corticosteroids, narrowband UVB and methotrexate. We request authorization of the regimen above.
Dermatology consultation notes are enclosed. Sincerely, Priya Raman, MD.""",
        facts={"DOSE_WITHIN_LABEL": "150 mg subcutaneously at week 0 and week 4, then every 12 weeks",
               "DERM_CONSULT": "Prescriber: Priya Raman, MD (Dermatology)"}))
    return P


# --------------------------------------------------------------------------- filler: seven years of everything else

def _lab_value(rng, lo, hi, dec=1):
    return round(rng.uniform(lo, hi), dec)


def pcp_visit(rng, date) -> Page:
    wt = rng.randint(176, 198)
    topic = rng.choice([
        ("Hypertension follow-up", "Blood pressure at goal on lisinopril. Continue current dose. Reinforced low-sodium diet."),
        ("Type 2 diabetes follow-up", f"Hemoglobin A1c {_lab_value(rng, 6.4, 7.8)}%. Continue metformin. Foot exam normal. Annual eye exam due."),
        ("Depression follow-up", f"PHQ-9 score {rng.randint(3, 9)}. Mood stable on sertraline. Sleep improved. Continue current dose."),
        ("Annual wellness visit", "Age-appropriate screening reviewed. Mammogram, colon screening and vaccines addressed. Counseled on exercise."),
        ("Low back strain", "Muscle strain after gardening. No red flags. Heat, stretching and acetaminophen as needed. No imaging indicated."),
        ("Seasonal allergic rhinitis", "Nasal congestion and sneezing for two weeks. Start a nasal steroid spray and an oral antihistamine."),
        ("Hyperlipidemia follow-up", f"LDL {rng.randint(78, 118)} on atorvastatin. Continue. Diet counseling."),
        ("Insomnia", "Difficulty staying asleep. Sleep hygiene reviewed. Avoid evening caffeine. Short trial of melatonin."),
    ])
    body = f"""Provider: {PCP}    Location: Westgate Internal Medicine

Reason for visit: {topic[0]}.

Vitals: BP {rng.randint(112, 138)}/{rng.randint(68, 86)}, HR {rng.randint(64, 88)}, Temp 98.{rng.randint(0, 6)} F, SpO2 {rng.randint(96, 99)}% on room air, Wt {wt} lb.

History: The patient reports {rng.choice(['feeling well overall', 'no new concerns since the last visit', 'mild fatigue but otherwise well', 'good adherence to medications'])}. She has chronic plaque psoriasis managed by dermatology; see the dermatology notes for skin findings.
Past medical history: hypertension, type 2 diabetes mellitus, hyperlipidemia, depression, plaque psoriasis, basal cell carcinoma 2022.

Medications (reconciled): lisinopril 20 mg daily, metformin 1000 mg twice daily, atorvastatin 20 mg daily, sertraline 50 mg daily, topical corticosteroids as directed by dermatology.
Allergies: penicillin (rash).

Examination: General: well appearing. Cardiovascular: regular rate and rhythm, no murmur. Lungs: clear. Abdomen: soft, non-tender. Extremities: no edema.

Assessment and plan: {topic[1]} Return in {rng.choice([3, 4, 6, 12])} months or sooner as needed."""
    return Page(date, "PRIMARY CARE PROGRESS NOTE", body)


def lab_flowsheet(rng, date) -> Page:
    rows = [("Glucose, fasting", _lab_value(rng, 92, 148, 0), "mg/dL", "70-99"), ("Creatinine", _lab_value(rng, 0.7, 1.1, 2), "mg/dL", "0.6-1.2"),
            ("eGFR", _lab_value(rng, 74, 98, 0), "mL/min", ">60"), ("Sodium", rng.randint(137, 143), "mmol/L", "135-145"),
            ("Potassium", _lab_value(rng, 3.8, 4.8), "mmol/L", "3.5-5.1"), ("Calcium", _lab_value(rng, 9.0, 10.1), "mg/dL", "8.5-10.5"),
            ("Total cholesterol", rng.randint(150, 215), "mg/dL", "<200"), ("LDL cholesterol", rng.randint(78, 128), "mg/dL", "<100"),
            ("HDL cholesterol", rng.randint(44, 66), "mg/dL", ">50"), ("Triglycerides", rng.randint(90, 190), "mg/dL", "<150"),
            ("Hemoglobin A1c", _lab_value(rng, 6.3, 7.8), "%", "<7.0"), ("TSH", _lab_value(rng, 1.0, 3.4, 2), "mIU/L", "0.4-4.5"),
            ("WBC", _lab_value(rng, 4.8, 8.2), "K/uL", "4.0-11.0"), ("Hemoglobin", _lab_value(rng, 12.4, 14.2), "g/dL", "12.0-16.0"),
            ("Platelets", rng.randint(190, 320), "K/uL", "150-400"), ("AST", rng.randint(18, 32), "U/L", "10-40"), ("ALT", rng.randint(16, 34), "U/L", "7-40")]
    lines = [f"{n:<22}{v!s:<10}{u:<9}{r:<10}" for n, v, u, r in rows]
    body = f"Collected {date}. Ordering provider: {PCP}.\nTest                  Result    Units    Reference\n" + "\n".join(lines) + \
        "\nComment: Results reviewed. Routine monitoring. No critical values."
    return Page(date, "LABORATORY FLOWSHEET", body, font="cour")


def pharmacy(rng, date) -> Page:
    meds = [("Lisinopril 20 mg tablet", 90), ("Metformin 1000 mg tablet", 180), ("Atorvastatin 20 mg tablet", 90), ("Sertraline 50 mg tablet", 90),
            ("Clobetasol 0.05% ointment 60 g", 1), ("Fluticasone nasal spray", 1), ("Calcipotriene 0.005% ointment 60 g", 1)]
    picks = rng.sample(meds, 4)
    lines = "\n".join(f"{date}  {m:<36} qty {q:<4} days supply {rng.choice([30, 90])}  refills {rng.randint(0, 5)}  filled" for m, q in picks)
    return Page(date, "PHARMACY DISPENSING RECORD", f"Dispensing pharmacy: Westgate Community Pharmacy. Prescriber on file: {PCP}.\n\n{lines}\n\nPharmacist counseling offered and accepted. Insurance claim adjudicated at point of sale.", font="cour")


def phone_note(rng, date) -> Page:
    issue = rng.choice(["asks for a refill of her blood pressure medication", "reports itching on the scalp and asks for a refill of the medicated shampoo",
                        "asks whether the clinic received a faxed form for her employer", "asks to move her appointment to next week",
                        "reports a mild headache for two days; no fever, no neck stiffness", "asks about lab results from last week"])
    return Page(date, "TELEPHONE ENCOUNTER", f"""Caller: patient. Taken by: nurse, Westgate Internal Medicine.
The patient {issue}. Identity verified with name and date of birth.
Action: message routed to the provider. Refill authorized per protocol where applicable. Patient advised to call back or use the portal if symptoms change.
Callback number confirmed. Call duration {rng.randint(3, 11)} minutes.""")


def portal(rng, date) -> Page:
    q = rng.choice(["Could you send my last A1c to my pharmacist?", "My insurance card changed; where do I upload it?", "I need a copy of my vaccine record for travel.",
                    "Is it okay to take ibuprofen with my blood pressure pill?", "Thank you for the quick refill last week.", "Can I get a letter for my gym about my skin condition?"])
    return Page(date, "PATIENT PORTAL MESSAGE", f"""From: patient. To: Westgate Internal Medicine. Subject: Question.
{q}
Reply from clinic staff: Thank you for your message. {rng.choice(['We have sent the information to your portal inbox.', 'The provider reviewed this and approved it.', 'Please call the front desk and we will help you.'])}
This message is part of the medical record.""")


def imaging(rng, date) -> Page:
    exam = rng.choice([("CHEST X-RAY, 2 VIEWS", "Lungs are clear. Heart size is normal. No pleural effusion. No acute cardiopulmonary abnormality."),
                       ("RIGHT KNEE X-RAY", "Mild medial joint space narrowing. No fracture or effusion."),
                       ("SCREENING MAMMOGRAM", "No suspicious mass or calcification. BI-RADS 1."),
                       ("ABDOMINAL ULTRASOUND", "Liver of normal size and echotexture. Gallbladder without stones. No hydronephrosis.")])
    return Page(date, "RADIOLOGY REPORT", f"Exam: {exam[0]}. Ordering provider: {PCP}.\nFindings: {exam[1]}\nImpression: {exam[1].split('.')[-2] if rng.random() < 0.0 else 'No acute abnormality.'}\nRadiologist: electronically signed.")


def specialty_misc(rng, date) -> Page:
    kind = rng.choice([("OPHTHALMOLOGY EXAM", "Dilated diabetic eye exam. No retinopathy. Intraocular pressure 15 and 16 mmHg. Continue annual screening."),
                       ("PODIATRY DIABETIC FOOT EXAM", "Monofilament sensation intact. Pulses palpable. No ulcers. Nails thickened; routine care provided."),
                       ("DENTAL CLEARANCE LETTER", "Routine cleaning completed. No active dental infection. Cleared for elective procedures."),
                       ("PHYSICAL THERAPY NOTE", "Evaluation for low back strain. Core stabilization program, twice weekly for 4 weeks. Good rehab potential."),
                       ("EMERGENCY DEPARTMENT NOTE", "Flank pain. Urinalysis with microscopic hematuria. CT shows a 3 mm left ureteral stone. Discharged with analgesia and tamsulosin.")])
    return Page(date, kind[0], f"{kind[1]}\nProvider signature on file. Copy sent to primary care.")


def record_admin(rng, date) -> Page:
    kind = rng.choice(["IMMUNIZATION RECORD", "ALLERGY AND INTOLERANCE LIST", "PROBLEM LIST", "INSURANCE CORRESPONDENCE"])
    if kind == "IMMUNIZATION RECORD":
        body = "Influenza vaccine given each autumn. Tdap given 2021-04-12. Pneumococcal conjugate vaccine given 2022-10-04. Zoster series completed 2023. COVID-19 booster per schedule. No live vaccines given."
    elif kind == "ALLERGY AND INTOLERANCE LIST":
        body = "Penicillin: rash (moderate), recorded 2008. Sulfa drugs: no known reaction. Latex: none. Adhesive tape: mild irritation. Reviewed and confirmed with the patient."
    elif kind == "PROBLEM LIST":
        body = "1. Essential hypertension. 2. Type 2 diabetes mellitus without complications. 3. Hyperlipidemia. 4. Major depressive disorder, in remission. 5. Plaque psoriasis (dermatology). 6. History of basal cell carcinoma, 2022. 7. Nephrolithiasis, resolved."
    else:
        body = f"Explanation of benefits. Claim for services on {date} processed. Plan paid according to the benefit schedule; member responsibility applied to the deductible. This is not a bill. Questions: call member services."
    return Page(date, kind, body)


FILLERS = [(pcp_visit, 28), (lab_flowsheet, 24), (pharmacy, 14), (phone_note, 10), (portal, 8), (imaging, 5), (specialty_misc, 7), (record_admin, 8)]


def random_date(rng) -> str:
    y = rng.choice([2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026])
    m = rng.randint(1, 12 if y < 2026 else 9)
    return f"{y}-{m:02d}-{rng.randint(1, 27):02d}"


# --------------------------------------------------------------------------- assemble and render

def build_pages(seed: int = 5001, target: int = 152) -> list[Page]:
    rng = random.Random(seed)
    pages = key_pages()
    for fn, n in FILLERS:
        pages += [fn(rng, random_date(rng)) for _ in range(n)]
    # derm-adjacent filler: routine skin-check and wound-care notes that mention psoriasis words without decisive facts
    for _ in range(max(0, target - 4 - len(pages))):
        pages.append(phone_note(rng, random_date(rng)))
    pages.sort(key=lambda p: p.date)  # stable: same-day pages keep authored order
    return pages


def render_pdf(pages: list[Page], path: Path) -> list[str]:
    import pymupdf

    per_index = 58
    n_index = -(-len(pages) // per_index)
    total = 1 + n_index + len(pages)
    first_body = 2 + n_index
    index_lines = [f"p.{first_body + i:<4} {p.date}  {p.title}" for i, p in enumerate(pages)]
    cover = (f"FAX TRANSMISSION: EMR CHART EXPORT\nFrom: {PROVIDER}\nMember ID: {MEMBER}\nCPT/HCPCS: J3590\n\n"
             f"Clinical notes:\nChart export for prior authorization of an IL-23 inhibitor biologic. Patient {PATIENT}. "
             f"{total} pages. Encounter index on pages 2 to {1 + n_index}; encounters follow in date order.")
    texts = [(cover, "helv")]
    for k in range(n_index):
        chunk = index_lines[k * per_index:(k + 1) * per_index]
        texts.append((f"ENCOUNTER INDEX ({k + 1} of {n_index})\n\n" + "\n".join(chunk), "cour"))
    texts += [(p.text(), p.font) for p in pages]

    doc = pymupdf.open()
    for n, (text, font) in enumerate(texts, start=1):
        page = doc.new_page(width=612, height=792)
        page.insert_text((46, 34), f"SYNTHETIC EMR EXPORT | Patient: {PATIENT} | MRN {MRN} | DOB 1978-02-11", fontsize=8, fontname="helv")
        page.insert_text((46, 770), f"Confidential synthetic record, not real patient data | Page {n} of {total}", fontsize=8, fontname="helv")
        size = 7.6 if font == "cour" else 9
        left = page.insert_textbox(pymupdf.Rect(46, 54, 566, 752), text, fontsize=size, fontname=font, lineheight=1.25)
        assert left >= 0, f"page {n} overflows by {-left:.0f} pt"
    import shutil, tempfile  # save elsewhere, then copy over: replacing a file in place can be refused on synced folders

    with tempfile.TemporaryDirectory() as tmp:
        doc.save(Path(tmp) / "chart.pdf", garbage=3, deflate=True)
        shutil.copyfile(Path(tmp) / "chart.pdf", path)
    doc.close()
    return [t for t, _ in texts]


def main() -> None:
    from pa_engine.intake import TextPdfReader

    OUT.mkdir(exist_ok=True)
    pages = build_pages()
    pdf = OUT / "PA-5001.pdf"
    render_pdf(pages, pdf)
    transcript = TextPdfReader().transcribe(pdf)
    note_pages = transcript.clinical_note.split("\f")

    def pages_of(quote: str) -> list[int]:
        norm = lambda t: " ".join(t.split())  # noqa: E731
        hits = [n for n, t in enumerate(note_pages, start=1) if norm(quote) in norm(t)]
        assert hits, f"quote not found in the exported text: {quote!r}"
        return hits

    evidence: dict[str, list[dict]] = {}
    for p in pages:
        for cid, quote in p.facts.items():
            evidence.setdefault(cid, []).extend({"page": n, "quote": quote} for n in pages_of(quote))

    gold = {  # every statement below is decided by the latest dated record unless noted
        "DX_CONFIRMED": "MET", "SEV_BSA": "MET", "SEV_PASI": "MET", "SEV_SPECIAL_SITE": "MET", "SEV_DLQI": "MET",
        "TOPICAL_FAIL": "MET", "PHOTO_FAIL": "MET", "MTX_FAIL": "MET", "CSA_FAIL": "NOT_MET", "ACITRETIN_FAIL": "NOT_DOCUMENTED",
        "CONTINUATION": "NOT_MET", "TB_SCREEN": "MET", "HBV_SCREEN": "MET", "NO_ACTIVE_INFECTION": "MET",
        "NO_CONCURRENT_BIOLOGIC": "MET", "NO_ACTIVE_MALIGNANCY": "MET", "DERM_PRESCRIBER": "MET", "DERM_CONSULT": "MET",
        "DOSE_WITHIN_LABEL": "MET",
    }
    missing = [c for c, st in gold.items() if st != "NOT_DOCUMENTED" and c not in evidence]
    assert not missing, f"no evidence page recorded for: {missing}"
    request = {
        "request_id": "PA-5001", "policy_id": "BIO-PSO-01", "member_id": transcript.member_id, "provider": transcript.provider,
        "clinical_note": transcript.clinical_note,
        "gold": {"criteria": gold, "decision": "APPROVE", "evidence": evidence},
    }
    path = OUT / "requests.jsonl"
    others = [ln for ln in (path.read_text(encoding="utf-8").splitlines() if path.exists() else [])
              if ln.strip() and json.loads(ln)["request_id"] != "PA-5001"]
    path.write_text("\n".join(others + [json.dumps(request)]) + "\n", encoding="utf-8")
    print(f"PA-5001.pdf: {len(note_pages)} pages, {pdf.stat().st_size / 1e6:.2f} MB, {len(transcript.clinical_note):,} characters of text")
    print(f"evidence pages: " + ", ".join(f"{c}={[e['page'] for e in v]}" for c, v in evidence.items()))


if __name__ == "__main__":
    main()
