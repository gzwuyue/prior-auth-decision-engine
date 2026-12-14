"""Builds PA-4001: a long (10+ page) SYNTHETIC prior-authorization packet for a total knee replacement.

Everything here is fictional: the patient, providers, dates and results. No real PHI.

The packet is written like a real surgeon's submission: a letter of medical necessity, then years of
primary-care, orthopedic, physical-therapy, injection, weight-management, imaging and lab records. It is
deliberately hard for a reader that skims or pattern-matches:
  * Older notes contain misleading values (Kellgren-Lawrence grade 2, BMI above 40, "no prior injections",
    "no functional limitation", "declined physical therapy"). The latest records supersede them.
  * The LEFT knee is mild (grade 2); the requested RIGHT knee is grade 4. Laterality matters.
  * The evidence that decides each criterion sits deep in the packet, not in the cover letter.

    python data/make_long_case.py     # writes data/long_cases/requests.jsonl and PA-4001.pdf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_scans import DPI, render  # noqa: E402  (renders image-only fax pages)

OUT = HERE / "long_cases"
HEIGHT_IN = 64


def bmi(lb: int) -> float:
    return round(703 * lb / HEIGHT_IN**2, 1)


def vit(lb: int, bp: str, hr: int) -> str:
    return f"Vitals: BP {bp}, HR {hr}, Temp 98.2 F, SpO2 98% on room air, Wt {lb} lb, Ht 64 in, BMI {bmi(lb)}."


ROS = ("Review of systems: Constitutional: denies fever, chills, night sweats or unintentional weight loss. "
       "Cardiovascular: denies chest pain, palpitations or leg swelling. Respiratory: denies cough, wheeze or "
       "shortness of breath. GI: denies abdominal pain, nausea, vomiting or melena. GU: denies dysuria or "
       "hematuria. Neuro: denies numbness, tingling or focal weakness. Skin: denies rash or open wounds. "
       "Psych: denies depressed mood or anxiety. All other systems reviewed and negative apart from the "
       "musculoskeletal complaints above.")
SOC = ("Social history: lives with her husband in a two-story home with the bedroom upstairs. Former smoker "
       "(quit 2015, about 12 pack-years); denies current tobacco use. Alcohol: 1-2 drinks per month. Denies "
       "recreational drug use.")
FAM = ("Family history: mother had bilateral knee replacements. No family history of bleeding disorders or "
       "problems with anesthesia.")
ALG = "Allergies: penicillin (childhood rash). No known latex allergy."
BAR = "=" * 72

SECTIONS: list[str] = []

# ------------------------------------------------------------------ cover and letter
SECTIONS.append(f"""[SYNTHETIC TEST RECORD: fictional patient, providers and data. Not a real chart.]
{BAR}
PRIOR AUTHORIZATION PACKET: RIGHT TOTAL KNEE ARTHROPLASTY
Submitted by: Cedar Ridge Orthopedic Associates (fictional)
Surgeon: Dana Whitcombe, MD, Orthopedic Surgery
{BAR}
Contents: (1) letter of medical necessity; (2) primary care notes; (3) orthopedic notes, including injection and medication history; (4) physical therapy records; (5) medically supervised weight management records; (6) imaging report; (7) laboratory results; (8) pre-operative medical evaluation; (9) surgical plan and attestation. Records are filed roughly in date order.""")

SECTIONS.append(f"""{BAR}
SECTION 1. LETTER OF MEDICAL NECESSITY (dated 2026-10-08)
{BAR}
To the Utilization Management reviewer:

I am requesting authorization for a right total knee arthroplasty (CPT 27447) for the 66-year-old woman identified on the cover sheet. She has right knee osteoarthritis that has not responded to a prolonged course of nonoperative treatment and that now interferes with her daily life. I have followed her in my practice since February 2024, and I reviewed all of the enclosed records before writing this letter.

Because this is a long and detailed history, I have enclosed the complete primary care, orthopedic, therapy, injection, weight management, imaging and laboratory records rather than summarizing them here. I would be glad to discuss the case by phone or to arrange a peer-to-peer conversation if that would help.

Sincerely,
Dana Whitcombe, MD (fictional)""")

# ------------------------------------------------------------------ primary care 2023
SECTIONS.append(f"""{BAR}
SECTION 2. PRIMARY CARE NOTES (Maple Street Primary Care, fictional)
{BAR}
VISIT 2023-03-14. Provider: Dr. Okafor. Age 62.
Chief complaint: right knee pain for about 4 months.
HPI: The patient reports gradually worsening pain in the right knee, mostly along the inner side, that is worse with walking more than 20 minutes and when going up stairs. It is aching in quality and rated 4/10 on most days. There was no injury. She denies locking, giving way, fever, or redness of the joint. She reported no functional limitation in her activities of daily living at this time and walks about 30 minutes most mornings. No prior injections or surgery on this knee.
Past medical history: hypertension, hyperlipidemia, gastroesophageal reflux disease. No history of diabetes. No history of kidney disease at this time.
Medications: lisinopril 20 mg daily, atorvastatin 20 mg daily, omeprazole 20 mg daily.
{ALG}
{SOC}
{FAM}
{ROS}
{vit(232, "132/80", 76)}
Exam: Right knee: no warmth or effusion, mild crepitus with flexion, tenderness along the medial joint line, range of motion 0 to 125 degrees, ligaments stable. Left knee: full range of motion, no tenderness. Gait: normal, non-antalgic.
Imaging 2023-03-14, standing AP and lateral views of both knees: mild degenerative changes of both knees with minimal medial joint space narrowing and small marginal osteophytes. Kellgren-Lawrence grade 2 on the right and grade 2 on the left. No fracture, no effusion, alignment neutral.
Assessment: early right knee osteoarthritis, with mild left knee changes. Obesity (BMI {bmi(232)}).
Plan: start naproxen 500 mg twice daily with food for 4 to 6 weeks, then as needed. Acetaminophen as needed. Home exercise handout given. Counseled on weight loss; target 10 percent of body weight. Follow up in 6 months, sooner if worse.""")

SECTIONS.append(f"""VISIT 2023-09-19. Provider: Dr. Okafor. Age 63.
Chief complaint: follow-up of right knee pain.
HPI: Pain is now 5/10 and more constant. Naproxen helps partially but she has had some heartburn. She has been using an over-the-counter neoprene knee sleeve with little benefit. She is still able to do her own shopping and housework but avoids long walks. A referral to physical therapy was offered today; the patient declined physical therapy at this time because she is the main caregiver for her husband after his hip surgery and cannot attend appointments.
Medications: lisinopril 20 mg daily, atorvastatin 20 mg daily, omeprazole 20 mg daily (dose increased for heartburn), naproxen 500 mg twice daily.
{vit(235, "136/82", 78)}
Exam: Right knee: trace effusion, medial joint line tenderness, crepitus, range of motion 0 to 120 degrees. Gait: mildly antalgic on the right.
Labs 2023-09-19: creatinine 1.0, eGFR 68, hemoglobin A1c 6.1 percent (prediabetes range), LDL 96.
Assessment: right knee osteoarthritis, slowly progressing; prediabetes; obesity (BMI {bmi(235)}).
Plan: continue naproxen with food and omeprazole; recommend a referral to orthopedics if pain is not better by early next year; encouraged low-impact exercise and weight loss. Patient to reconsider physical therapy when her husband has recovered.
{ROS}""")

# ------------------------------------------------------------------ ortho 2024
SECTIONS.append(f"""{BAR}
SECTION 3. ORTHOPEDIC NOTES (Cedar Ridge Orthopedic Associates, fictional)
{BAR}
VISIT 2024-02-06. New patient consultation. Provider: Dr. Whitcombe. Age 63.
Reason for referral: persistent right knee pain for 14 months despite naproxen and a knee sleeve.
HPI: Pain is 6/10, worse with stairs, rising from a chair and walking more than 10 minutes. She has difficulty with stairs and has begun to hold the rail. Mild morning stiffness under 15 minutes. No mechanical locking. No prior knee surgery. She has not had any corticosteroid injection before today.
Past medical history: hypertension, hyperlipidemia, GERD, prediabetes. {SOC}
{FAM}
{ALG}
{vit(238, "134/80", 74)}
Exam: Right knee: small effusion, medial joint line tenderness, varus alignment on standing, crepitus, range of motion 3 to 115 degrees, no ligamentous laxity, neurovascular status intact. Left knee: mild medial tenderness, full range of motion.
Imaging 2024-02-06, weight-bearing AP, lateral and Merchant views, both knees, read by me: Right knee: moderate medial joint space narrowing with osteophytes and subchondral sclerosis, Kellgren-Lawrence grade 3. Left knee: mild medial narrowing, Kellgren-Lawrence grade 2.
Assessment: right knee osteoarthritis, progressed since 2023 imaging; obesity, BMI {bmi(238)}.
Plan: Corticosteroid injection performed today in the right knee (triamcinolone 40 mg with 4 mL of 1 percent lidocaine) under sterile technique without complication. Continue naproxen 500 mg twice daily. Strongly recommended a course of formal physical therapy and weight reduction. Arthroplasty was discussed as a possible future option but is not appropriate yet. Return in 4 months.
{ROS}""")

SECTIONS.append(f"""VISIT 2024-06-18. Follow-up. Provider: Dr. Whitcombe. Age 64.
Interval history: The injection on 2024-02-06 gave good relief for about 6 weeks, then pain returned to 6 to 7/10. Naproxen was stopped by her primary care physician on 2024-05-30 because her kidney function declined (eGFR 52, chronic kidney disease stage 3a); she now takes acetaminophen. She has not yet started physical therapy because of caregiving duties.
{vit(239, "138/84", 80)}
Exam: Right knee: moderate effusion, medial joint line tenderness, varus alignment, range of motion 5 to 110 degrees. Antalgic gait.
Plan: Repeat corticosteroid injection #2 given today (triamcinolone 40 mg with lidocaine). Because NSAIDs are now contraindicated, prescribed topical diclofenac 1 percent gel four times daily to the knee and scheduled acetaminophen 1000 mg three times daily (maximum 3 g per day). Prescribed a hinged knee brace with an unloading strap. Prescribed a single-point cane for use in the left hand. Discussed again that weight reduction and a supervised exercise program are the most useful next steps.
Medications: lisinopril 20 mg daily, atorvastatin 20 mg daily, omeprazole 20 mg daily, acetaminophen 1000 mg three times daily, diclofenac 1 percent gel.
{ROS}""")

# ------------------------------------------------------------------ primary care Nov 2024
SECTIONS.append(f"""{BAR}
SECTION 2 (continued). PRIMARY CARE NOTE
{BAR}
VISIT 2024-11-12. Provider: Dr. Okafor. Age 64.
Chief complaint: diabetes and kidney follow-up; knee pain.
HPI: Her hemoglobin A1c has risen to 7.1 percent, consistent with type 2 diabetes. Right knee pain is 7/10 and now limits her walking to about two blocks. She says the injections gave only short relief. Her husband has recovered well, so she is now able to attend therapy.
{vit(241, "136/78", 76)}
Labs 2024-11-12: creatinine 1.1, eGFR 54 (CKD stage 3a, stable), hemoglobin A1c 7.1 percent, LDL 88, urine albumin/creatinine ratio 22 mg/g.
Assessment: (1) Type 2 diabetes mellitus, new diagnosis. (2) CKD stage 3a. (3) Right knee osteoarthritis. (4) Obesity, BMI {bmi(241)}.
Plan: start metformin 500 mg twice daily (acceptable at this eGFR). Referral placed today to physical therapy and to a medically supervised weight management program (registered dietitian visits). Dr. Whitcombe's office has advised that a total knee replacement would not be offered while BMI is above 40 and diabetes is not yet controlled, so these referrals are intended to meet those goals.
{ROS}
{SOC}""")

# ------------------------------------------------------------------ physical therapy
SECTIONS.append(f"""{BAR}
SECTION 4. PHYSICAL THERAPY RECORDS (Lakeview Outpatient Rehabilitation, fictional)
{BAR}
INITIAL EVALUATION 2025-01-21. Therapist: Marcus Lind, PT, DPT. Diagnosis: right knee osteoarthritis. Referral from Dr. Okafor.
Subjective: 64-year-old woman with right knee pain for over two years, 7/10 at worst and 5/10 at rest. Aggravated by stairs, prolonged standing and getting up from low chairs. Uses a cane outdoors. Goals: walk 20 minutes, climb a flight of stairs, return to aquatic exercise.
Objective: Weight 240 lb, BMI {bmi(240)}. Range of motion right knee 5 to 108 degrees. Quadriceps strength 4-/5 on the right. Timed Up and Go 17.2 seconds. 30-second chair stand: 6 stands. Lower Extremity Functional Scale (LEFS): 28 out of 80. Gait: antalgic, decreased stance time on the right.
Assessment: Moderate to severe functional limitation due to pain and weakness. Fair rehabilitation potential given the severity of the arthritis.
Plan of care: 2 visits per week for 6 weeks, with re-evaluation and a possible extension. Therapeutic exercise, quadriceps and hip strengthening, gait training, modalities for pain, and a home exercise program.

PROGRESS NOTE, VISITS 1 TO 8 (2025-01-21 to 2025-02-20). Attended 8 of 8 scheduled visits. Pain 7/10 at worst and 6/10 after exercise sessions. Quadriceps strength 4-/5 improving to 4/5. Timed Up and Go 16.9 seconds. The patient is compliant with the home program, performing it 5 days per week. Pain flares after sessions that include stair work. Plan of care extended by 6 weeks.

PROGRESS NOTE, VISITS 9 TO 16 (2025-02-24 to 2025-03-27). Attended 8 of 8 visits. Added closed-chain strengthening and recumbent bike. Pain 6/10 to 7/10; LEFS 30 out of 80. Range of motion 4 to 110 degrees. The patient reports that benefits do not carry over between sessions. Range of motion and strength have improved modestly, but pain with weight bearing and stair climbing remains unchanged.

PROGRESS NOTE, VISITS 17 TO 24 (2025-03-31 to 2025-04-14). Attended 8 of 8 visits. Pain 6/10 at best. LEFS 31 out of 80. Timed Up and Go 15.8 seconds; 30-second chair stand 7 stands. Reached a plateau for three consecutive weeks.

DISCHARGE SUMMARY 2025-04-15. Completed 24 visits over 12 weeks with full attendance and good adherence to the home program. Outcome: pain 7/10 to 6/10 (minimal improvement); LEFS 28 to 31 out of 80 (below the minimal clinically important difference of 9 points); Timed Up and Go 17.2 to 15.8 seconds; she remains unable to climb more than four steps without stopping. Functional goals were not met. Recommend return to the referring orthopedic surgeon to discuss further options. Therapist: Marcus Lind, PT, DPT.""")

# ------------------------------------------------------------------ ortho 2025
SECTIONS.append(f"""{BAR}
SECTION 3 (continued). ORTHOPEDIC NOTES
{BAR}
VISIT 2025-05-13. Follow-up. Provider: Dr. Whitcombe. Age 64.
Interval history: She completed 12 weeks of physical therapy (24 visits) with minimal improvement, as documented in the discharge summary above. Pain is 7/10. She uses a cane and the hinged brace.
{vit(236, "134/78", 74)}
Exam: Right knee: moderate effusion, medial tenderness, varus alignment, range of motion 4 to 108 degrees.
Plan: Because of the CKD, NSAIDs are not an option. A series of three weekly intra-articular hyaluronic acid injections was started today in the right knee (2025-05-13, 2025-05-20 and 2025-05-27). Continue brace, cane, acetaminophen and topical diclofenac. She was asked to continue the supervised weight management program.

VISIT 2025-08-05. Follow-up after hyaluronic acid series. Provider: Dr. Whitcombe. Age 65.
Interval history: No meaningful benefit from the three hyaluronic acid injections; pain remains 7/10 ten weeks after the last injection. She is walking with the cane daily. She has lost weight with the program.
{vit(231, "130/76", 72)}
Exam: Right knee: effusion, varus 6 degrees, medial joint line tenderness, range of motion 5 to 105 degrees.
Assessment: right knee osteoarthritis not responding to physical therapy, two corticosteroid injections, a hyaluronic acid series, bracing and acetaminophen; NSAIDs contraindicated.
Plan: The patient wants to continue nonoperative treatment and further weight loss before deciding about surgery. Return in 6 months or sooner.
{ROS}""")

# ------------------------------------------------------------------ weight management
SECTIONS.append(f"""{BAR}
SECTION 5. MEDICALLY SUPERVISED WEIGHT MANAGEMENT (Greenfield Nutrition Clinic, fictional)
{BAR}
Program: structured diet and activity program with a registered dietitian (J. Moreno, RD), visits every 4 to 8 weeks. Enrolled 2025-02-04 on referral from Dr. Okafor. No weight-loss medication was used. Diet: about 1,500 kcal per day, Mediterranean pattern. Activity: home exercise program from physical therapy, then aquatic exercise twice weekly from 2025-09 until knee pain stopped her in 2026-06.
Weights recorded at the clinic (height 64 in):
- 2025-02-04: 240 lb (BMI {bmi(240)})
- 2025-05-13: 236 lb (BMI {bmi(236)})
- 2025-08-05: 231 lb (BMI {bmi(231)})
- 2025-11-18: 227 lb (BMI {bmi(227)})
- 2026-03-10: 222 lb (BMI {bmi(222)})
- 2026-06-23: 219 lb (BMI {bmi(219)})
- 2026-09-22: 215 lb (BMI {bmi(215)})
Summary 2026-09-22: Total loss of 25 lb (10.4 percent of starting weight) over 19 months. The patient attended 15 of 16 scheduled visits. Current BMI {bmi(215)}. She is adherent with the plan and the clinic supports proceeding with her surgery plans.""")

SECTIONS.append(f"""VISIT 2026-03-10. Follow-up. Provider: Dr. Whitcombe. Age 65.
Interval history: Pain is 8/10 and now wakes her at night. She has been using the cane daily for more than a year and the brace for most activities. She has a daughter's wedding in June and wishes to avoid surgery before then.
{vit(222, "132/78", 72)}
Exam: Right knee: moderate effusion, marked crepitus, varus 8 degrees, range of motion 5 to 105 degrees, antalgic gait with cane.
Plan: Corticosteroid injection #3 in the right knee today (triamcinolone 40 mg with lidocaine); she was told that repeated steroid injections carry diminishing benefit and some risk to cartilage and to glucose control. Her BMI is now below 40, which satisfies the earlier requirement. Surgery was discussed in detail and she wishes to wait until after the wedding. Return in 3 months, sooner if worse.
Telephone follow-up 2026-03-31: the injection helped for less than two weeks.
{ROS}""")

# ------------------------------------------------------------------ imaging
SECTIONS.append(f"""{BAR}
SECTION 6. IMAGING REPORT (Cedar Ridge Imaging, fictional)
{BAR}
EXAM: Bilateral knees, weight-bearing AP, lateral, Merchant and Rosenberg views. DATE: 2026-09-14. INDICATION: right knee pain, surgical planning.
COMPARISON: 2024-02-06 and 2023-03-14.
FINDINGS, RIGHT KNEE: Severe tricompartmental osteoarthritis, greatest in the medial compartment where there is complete loss of the joint space with bone-on-bone contact. Subchondral sclerosis and cysts of the medial tibial plateau and femoral condyle. Large marginal osteophytes. Varus alignment of 8 degrees. Small joint effusion. No fracture or hardware. Kellgren-Lawrence grade 4. Progression compared with 2024-02-06 when the findings were graded Kellgren-Lawrence grade 3.
FINDINGS, LEFT KNEE: Mild medial joint space narrowing with small osteophytes. No effusion. Kellgren-Lawrence grade 2, unchanged from prior studies.
IMPRESSION: 1. Advanced (end-stage) osteoarthritis of the right knee, Kellgren-Lawrence grade 4, with bone-on-bone medial compartment contact. 2. Mild osteoarthritis of the left knee, Kellgren-Lawrence grade 2.
Radiologist: R. Patel, MD (fictional).""")

# ------------------------------------------------------------------ surgical consult 2026-09
SECTIONS.append(f"""{BAR}
SECTION 3 (continued). ORTHOPEDIC SURGICAL CONSULTATION
{BAR}
VISIT 2026-09-22. Pre-surgical evaluation. Provider: Dr. Whitcombe. Age 66.
HPI: The patient is a 66-year-old woman with long-standing right knee osteoarthritis, with symptoms now present for nearly four years. Pain is 8/10 with activity and 5/10 at rest and wakes her two to three times a night. Function has declined clearly since last year:
- Walking: she walks with a single-point cane and is limited to about one block before she must stop and rest.
- Stairs: she has difficulty climbing stairs; she goes up one step at a time using the handrail and has moved her bed to the downstairs den because she can no longer manage the stairs to the bedroom.
- Standing: unable to stand for more than about 10 minutes to prepare a meal, and she sits on a stool in the kitchen.
- Other: unable to kneel or squat; needs help getting in and out of the car; she stopped her aquatic exercise classes in June because of pain.
LEFS today: 24 out of 80. Knee Society pain score is severe. Her left knee causes only mild occasional discomfort and is not the limiting problem.
Treatment history to date (all for the right knee): (a) naproxen 2023-03 to 2024-05, stopped because of declining kidney function; (b) home exercise program from 2023; (c) corticosteroid injections on 2024-02-06, 2024-06-18 and 2026-03-10, each with relief of six weeks or less and the last with less than two weeks; (d) hinged unloading brace and cane since 2024-06; (e) formal physical therapy, 24 visits over 12 weeks from 2025-01-21 to 2025-04-15, with minimal improvement; (f) three-injection hyaluronic acid series in 2025-05 without benefit; (g) acetaminophen and topical diclofenac for more than two years; (h) medically supervised weight management since 2025-02, with a 25 lb loss. Conservative management has therefore been tried for well over 3 months and has failed.
Past surgical history: no prior knee surgery. No history of knee infection.
{SOC}
{FAM}
{ALG}
{vit(215, "128/76", 70)}
Exam: Right knee: moderate effusion, marked crepitus, medial joint line tenderness, fixed varus deformity of 8 degrees, range of motion 5 to 105 degrees, extensor mechanism intact, ligaments stable, calf soft and non-tender, distal pulses and sensation intact. Gait: antalgic with cane. Left knee: range of motion 0 to 130 degrees, mild medial tenderness, stable.
Imaging: weight-bearing radiographs 2026-09-14 reviewed personally and with the radiology report above: right knee Kellgren-Lawrence grade 4 with bone-on-bone medial compartment; left knee grade 2.
Assessment: End-stage osteoarthritis of the right knee with significant functional limitation, refractory to comprehensive nonoperative treatment. Current BMI {bmi(215)}, below 40. Hemoglobin A1c 6.9 percent in 2026-03.
Plan: Proceed with right total knee arthroplasty. Pre-operative medical evaluation requested. Risks, benefits and alternatives were reviewed and the patient wishes to proceed.
{ROS}""")

# ------------------------------------------------------------------ pre-op
SECTIONS.append(f"""{BAR}
SECTION 7. LABORATORY RESULTS SUMMARY
{BAR}
Date        Creatinine  eGFR  HbA1c   Notes
2023-09-19  1.0         68    6.1     prediabetes range
2024-05-28  1.2         52    6.3     CKD 3a; naproxen stopped 2024-05-30
2024-11-12  1.1         54    7.1     type 2 diabetes diagnosed; metformin started
2025-05-13  1.1         55    6.9
2026-03-10  1.1         54    6.9
2026-10-05  1.1         55    6.8     pre-operative panel; hemoglobin 13.1, albumin 4.0
No evidence of active infection on any panel. C-reactive protein 2.1 mg/L on 2026-10-05 (normal).""")

SECTIONS.append(f"""{BAR}
SECTION 8. PRE-OPERATIVE MEDICAL EVALUATION (Maple Street Primary Care, fictional)
{BAR}
VISIT 2026-10-05. Provider: Dr. Okafor. Age 66. Requested by Dr. Whitcombe for right total knee arthroplasty.
Interval history: no chest pain, dyspnea, syncope or palpitations. Functional capacity is limited by the knee, not by cardiopulmonary symptoms. She walks one block with a cane. No prior problems with anesthesia. No personal history of blood clots. No active infection; dental examination on 2026-09-30 found no active disease.
Past medical history: hypertension, hyperlipidemia, type 2 diabetes mellitus (diet and metformin), CKD stage 3a, GERD, obesity (improving). No coronary disease, heart failure, stroke or sleep apnea.
Medications: lisinopril 20 mg daily, atorvastatin 40 mg daily, omeprazole 20 mg daily, metformin 1000 mg twice daily, vitamin D3 2000 units daily, acetaminophen 1000 mg three times daily, diclofenac 1 percent gel to the right knee. No anticoagulants or antiplatelet agents. {ALG}
{SOC} Nicotine-free for more than 10 years; urine cotinine negative.
{vit(214, "126/74", 68)}
Exam: well appearing; heart regular without murmur; lungs clear; no peripheral edema; no skin breakdown around the right knee. Airway Mallampati class II.
Studies: ECG 2026-10-05: normal sinus rhythm, no ischemic changes. Chest radiograph: clear.
Labs 2026-10-05: hemoglobin 13.1 g/dL, white blood cell count 6.4, platelets 241, creatinine 1.1, eGFR 55, potassium 4.3, albumin 4.0, hemoglobin A1c 6.8 percent, INR 1.0.
Assessment: She is medically optimized for elective total knee arthroplasty. Perioperative cardiac risk is acceptable. Her diabetes is well controlled (A1c 6.8 percent) and her BMI is {bmi(214)}. Hold metformin on the morning of surgery and resume when eating. Continue statin. Hold lisinopril the morning of surgery.
{ROS}""")


SECTIONS.append(f"""{BAR}
SECTION 9. SURGICAL PLAN AND ATTESTATION
{BAR}
Requested procedure: right total knee arthroplasty, CPT 27447, cemented posterior-stabilized implant. Surgeon: Dana Whitcombe, MD. Facility: Cedar Ridge Surgical Hospital (fictional), planned inpatient stay of 1 to 2 nights. Target surgery date: 2026-11-19. Anesthesia: spinal with adductor canal block. Venous thromboembolism prophylaxis: aspirin 81 mg twice daily for 28 days. Post-operative physical therapy has been arranged to start on the day of surgery, followed by outpatient therapy 2 to 3 times weekly for 6 weeks. Home: first-floor bedroom already set up; husband available to assist.
Attestation: I attest that the enclosed records are accurate and that the patient has received the nonoperative treatments listed above for the right knee, without sufficient benefit.
Dana Whitcombe, MD (fictional)   2026-10-08""")

NOTE = "\n\n".join(s.strip() for s in SECTIONS)

REQUEST = {
    "request_id": "PA-4001",
    "policy_id": "TKA-01",
    "member_id": "M-90417",
    "provider": "Cedar Ridge Orthopedic Associates",
    "clinical_note": NOTE,
    "gold": {
        "criteria": {"RADIOGRAPHIC_OA": "MET", "FAILED_CONSERVATIVE": "MET",
                     "FUNCTIONAL_LIMITATION": "MET", "BMI_UNDER_40": "MET"},
        "decision": "APPROVE",
    },
}


def main() -> None:
    import json as _json

    policies = {p["policy_id"]: p for p in _json.loads((HERE / "policies.json").read_text())["policies"]}
    OUT.mkdir(exist_ok=True)
    # Keep any other long cases (for example PA-5001) that share this file.
    path = OUT / "requests.jsonl"
    others = [ln for ln in (path.read_text(encoding="utf-8").splitlines() if path.exists() else [])
              if ln.strip() and json.loads(ln)["request_id"] != REQUEST["request_id"]]
    path.write_text("\n".join([json.dumps(REQUEST)] + others) + "\n", encoding="utf-8")
    pages = render(REQUEST, policies[REQUEST["policy_id"]])
    path = OUT / "PA-4001.pdf"
    pages[0].save(path, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    print(f"{path}: {len(pages)} pages, {len(NOTE):,} characters, ~{len(NOTE.split()):,} words")


if __name__ == "__main__":
    main()
