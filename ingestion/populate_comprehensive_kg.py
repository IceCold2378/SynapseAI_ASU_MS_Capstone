"""
Comprehensive Neo4j Knowledge Graph Ingestion & Enrichment Script

Populates the Neo4j Knowledge Graph with verified medical facts:
1. Core Diseases (Pneumonia, Heart Hemorrhage, Brain Hemorrhage, Heart Attack,
   Heart Failure, Asthma, COPD, Hypertension, Diabetes, Stroke, etc.)
2. Clinical Symptoms with HAS_SYMPTOM relationships
3. Clinical Precautions & Protocols with HAS_PRECAUTION relationships
4. Curated Medications with TREATS relationships (first_line, second_line)
5. Critical Contraindications with CONTRAINDICATED_WITH relationships
6. Drug-Drug Interactions with INTERACTS_WITH relationships (major, moderate)
"""

import os
import sys
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Add project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.ssl_bootstrap import configure_ssl_certificates

load_dotenv()
configure_ssl_certificates()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

# =============================================================================
# 1. DISEASES & CLINICAL DATA
# =============================================================================

DISEASES_DATA = [
    {
        "name": "Pneumonia",
        "cui": "C0032285",
        "description": "Infection that inflames air sacs in one or both lungs, which may fill with fluid or pus causing cough with phlegm, fever, chills, and difficulty breathing.",
        "symptoms": [
            "Cough with phlegm or pus",
            "Fever and chills",
            "Shortness of breath (dyspnea)",
            "Pleuritic chest pain",
            "Fatigue",
            "Hypoxemia (low SpO2)",
            "Tachypnea (rapid breathing)",
            "Crackles / rales on auscultation"
        ],
        "precautions": [
            "Administer empiric antibiotics promptly within 4-6 hours",
            "Monitor pulse oximetry and administer supplemental oxygen as needed",
            "Ensure adequate hydration and electrolyte balance",
            "Obtain sputum and blood cultures prior to antibiotic initiation if hospitalized",
            "Perform follow-up chest radiography to evaluate resolution"
        ],
        "treatments": [
            {"drug": "Azithromycin", "line": "first_line", "notes": "Outpatient empiric macrolide coverage for atypical pathogens"},
            {"drug": "Amoxicillin", "line": "first_line", "notes": "High-dose amoxicillin for outpatient community-acquired pneumonia"},
            {"drug": "Ceftriaxone", "line": "first_line", "notes": "Inpatient 3rd generation cephalosporin covering Streptococcus pneumoniae"},
            {"drug": "Levofloxacin", "line": "first_line", "notes": "Respiratory fluoroquinolone for hospitalized patients or penicillin-allergic"},
            {"drug": "Doxycycline", "line": "second_line", "notes": "Alternative outpatient coverage for mild community-acquired pneumonia"},
            {"drug": "Vancomycin", "line": "second_line", "notes": "Added when MRSA is suspected or in severe hospital-acquired pneumonia"}
        ]
    },
    {
        "name": "Heart Hemorrhage",
        "cui": "C0018800",
        "description": "Acute bleeding within or around the heart, including hemopericardium, pericardial hemorrhage, and cardiac tamponade leading to compromised cardiac filling.",
        "symptoms": [
            "Hypotension (low blood pressure)",
            "Jugular venous distension",
            "Muffled / distant heart sounds (Beck's triad)",
            "Pulsus paradoxus",
            "Sudden severe chest pain",
            "Tachycardia",
            "Dyspnea and orthopnea",
            "Syncope / acute collapse"
        ],
        "precautions": [
            "IMMEDIATE surgical / cardiology consultation for emergency pericardiocentesis",
            "IMMEDIATELY discontinue all anticoagulants and antiplatelet agents",
            "Prepare specific reversal agents (Protamine, Vitamin K, Kcentra, Idarucizumab)",
            "Maintain continuous invasive arterial blood pressure and EKG monitoring",
            "Avoid positive pressure mechanical ventilation if possible as it worsens venous return"
        ],
        "treatments": [
            {"drug": "Protamine Sulfate", "line": "first_line", "notes": "Reversal of unfractionated and low-molecular-weight heparin"},
            {"drug": "Vitamin K (Phytonadione)", "line": "first_line", "notes": "Reversal of warfarin-induced coagulopathy"},
            {"drug": "Prothrombin Complex Concentrate (Kcentra)", "line": "first_line", "notes": "Rapid 4-factor reversal of direct oral anticoagulants and warfarin"},
            {"drug": "Tranexamic Acid (TXA)", "line": "second_line", "notes": "Antifibrinolytic agent to stabilize clot formation and reduce bleeding"},
            {"drug": "Norepinephrine", "line": "second_line", "notes": "Vasopressor support to maintain coronary perfusion pressure during resuscitation"}
        ]
    },
    {
        "name": "Paralysis (brain hemorrhage)",
        "cui": "C0553692",
        "description": "Acute intracerebral hemorrhage or hemorrhagic stroke caused by rupture of a cerebral blood vessel, resulting in localized bleeding, tissue damage, and neurological deficits.",
        "symptoms": [
            "Sudden severe headache (thunderclap)",
            "Unilateral weakness / hemiparesis",
            "Facial droop",
            "Dysarthria / aphasia (speech difficulty)",
            "Altered level of consciousness",
            "Nausea and projectile vomiting",
            "Seizures",
            "Unequal pupil reactivity"
        ],
        "precautions": [
            "Emergent non-contrast head CT to rule out ischemic stroke before any therapy",
            "IMMEDIATELY STOP and REVERSE all anticoagulants and antiplatelets",
            "Rapid systolic blood pressure reduction to target 140 mmHg with IV antihypertensives",
            "Elevate head of bed to 30 degrees to optimize cerebral venous drainage",
            "Neurosurgical consultation for possible hematoma evacuation or ICP monitor"
        ],
        "treatments": [
            {"drug": "Nicardipine", "line": "first_line", "notes": "Continuous IV infusion for precise blood pressure titration in acute ICH"},
            {"drug": "Labetalol", "line": "first_line", "notes": "IV boluses for acute blood pressure lowering in acute hemorrhage"},
            {"drug": "Mannitol", "line": "first_line", "notes": "Osmotic diuretic for elevated intracranial pressure and cerebral edema"},
            {"drug": "Prothrombin Complex Concentrate (Kcentra)", "line": "first_line", "notes": "Immediate reversal if patient is on anticoagulation"},
            {"drug": "Hypertonic Saline (3%)", "line": "second_line", "notes": "Alternative osmotic agent to reduce cerebral edema and ICP"},
            {"drug": "Levetiracetam (Keppra)", "line": "second_line", "notes": "Prophylaxis against early post-hemorrhage seizures"}
        ]
    },
    {
        "name": "Heart attack",
        "cui": "C0027051",
        "description": "Acute myocardial infarction (STEMI or NSTEMI) resulting from sudden occlusion of a coronary artery, leading to myocardial ischemia, necrosis, and cardiac dysfunction.",
        "symptoms": [
            "Crushing substernal chest pressure / pain",
            "Radiation to left arm, neck, or jaw",
            "Diaphoresis (cold sweats)",
            "Shortness of breath",
            "Nausea and lightheadedness",
            "Elevated cardiac troponin",
            "ST-segment elevation or depression on ECG",
            "Ventricular arrhythmias"
        ],
        "precautions": [
            "Activate emergency cardiac catheterization lab for primary PCI within 90 minutes",
            "Obtain immediate 12-lead ECG and repeat troponin biomarkers",
            "Administer chewable aspirin immediately unless contraindicated",
            "Continuous telemetry monitoring for life-threatening arrhythmias",
            "Evaluate bleeding risk before starting dual antiplatelet and anticoagulant therapy"
        ],
        "treatments": [
            {"drug": "Aspirin", "line": "first_line", "notes": "325mg loading dose chewable antiplatelet therapy"},
            {"drug": "Clopidogrel", "line": "first_line", "notes": "P2Y12 inhibitor loading dose for dual antiplatelet therapy (DAPT)"},
            {"drug": "Nitroglycerin", "line": "first_line", "notes": "Sublingual / IV vasodilator for ischemic chest pain relief"},
            {"drug": "Atorvastatin", "line": "first_line", "notes": "High-intensity statin (80mg) initiated immediately for plaque stabilization"},
            {"drug": "Metoprolol", "line": "first_line", "notes": "Beta blocker within 24h if hemodynamically stable without heart failure"},
            {"drug": "Heparin", "line": "first_line", "notes": "Anticoagulation during PCI / acute ACS phase"},
            {"drug": "Alteplase", "line": "second_line", "notes": "Fibrinolytic therapy only if PCI is unavailable within 120 minutes"}
        ]
    },
    {
        "name": "Heart failure",
        "cui": "C0018801",
        "description": "Complex clinical syndrome characterized by structural or functional impairment of ventricular filling or ejection, causing systemic congestion and reduced cardiac output.",
        "symptoms": [
            "Dyspnea on exertion",
            "Orthopnea and paroxysmal nocturnal dyspnea",
            "Bilateral lower extremity edema",
            "Jugular venous distention",
            "S3 gallop on auscultation",
            "Elevated BNP / NT-proBNP",
            "Pulmonary crackles",
            "Weight gain from fluid retention"
        ],
        "precautions": [
            "Daily weight monitoring to detect fluid overload early",
            "Sodium restriction (< 2g/day) and fluid restriction if hyponatremic",
            "Regular monitoring of renal function and serum potassium (especially with RAAS inhibitors)",
            "Avoid NSAIDs which exacerbate renal vasoconstriction and fluid retention",
            "Titrate guideline-directed medical therapy (GDMT) to target doses"
        ],
        "treatments": [
            {"drug": "Lisinopril", "line": "first_line", "notes": "ACE inhibitor to reduce afterload and mortality in HFrEF"},
            {"drug": "Metoprolol Succinate", "line": "first_line", "notes": "Cardioselective beta-1 blocker proven to reduce mortality"},
            {"drug": "Furosemide", "line": "first_line", "notes": "Loop diuretic for acute and maintenance decongestion"},
            {"drug": "Spironolactone", "line": "first_line", "notes": "Mineralocorticoid receptor antagonist for mortality reduction in HFrEF"},
            {"drug": "Empagliflozin", "line": "first_line", "notes": "SGLT2 inhibitor for cardiovascular mortality and hospitalization reduction"},
            {"drug": "Sacubitril/Valsartan", "line": "first_line", "notes": "ARNI replacing ACEI for superior mortality reduction"},
            {"drug": "Carvedilol", "line": "second_line", "notes": "Non-selective beta/alpha-1 blocker alternative for HFrEF"}
        ]
    },
    {
        "name": "Hypertension",
        "cui": "C0020538",
        "description": "Persistent elevation of systemic arterial blood pressure (systolic >= 130 mmHg or diastolic >= 80 mmHg) increasing cardiovascular, cerebrovascular, and renal risk.",
        "symptoms": [
            "Often asymptomatic (silent killer)",
            "Occipital morning headaches",
            "Dizziness and lightheadedness",
            "Epistaxis (nosebleeds) in severe spikes",
            "Visual blurring",
            "Tinnitus",
            "Elevated systolic / diastolic readings"
        ],
        "precautions": [
            "Adopt DASH diet (low sodium, high potassium)",
            "Regular home blood pressure logging",
            "Moderate aerobic exercise 150 minutes per week",
            "Limit alcohol intake and discontinue smoking",
            "Periodic screening for end-organ damage (creatinine, urine albumin, ECG)"
        ],
        "treatments": [
            {"drug": "Lisinopril", "line": "first_line", "notes": "First-line ACE inhibitor for non-black patients and diabetic nephropathy"},
            {"drug": "Amlodipine", "line": "first_line", "notes": "Dihydropyridine calcium channel blocker for first-line monotherapy or combination"},
            {"drug": "Hydrochlorothiazide", "line": "first_line", "notes": "Thiazide diuretic effective as first-line or synergistic add-on"},
            {"drug": "Losartan", "line": "first_line", "notes": "Angiotensin receptor blocker ideal for patients intolerant to ACE inhibitors"},
            {"drug": "Metoprolol", "line": "second_line", "notes": "Beta blocker indicated with compelling cardiac indications (post-MI, CAD)"}
        ]
    },
    {
        "name": "Bronchial Asthma",
        "cui": "C0004096",
        "description": "Chronic inflammatory disorder of the airways causing hyperresponsiveness, reversible airflow obstruction, bronchospasm, and respiratory symptoms.",
        "symptoms": [
            "Expiratory wheezing",
            "Shortness of breath",
            "Chest tightness",
            "Nocturnal and early morning cough",
            "Decreased peak expiratory flow (PEF)",
            "Use of accessory respiratory muscles during exacerbation"
        ],
        "precautions": [
            "Identify and avoid specific allergen triggers, cold air, and tobacco smoke",
            "Always carry a fast-acting rescue inhaler (Albuterol / ICS-Formoterol)",
            "Monitor peak flow regularly to guide stepped asthma action plan",
            "Avoid non-selective beta-blockers and aspirin in sensitive individuals",
            "Receive annual influenza and pneumococcal vaccinations"
        ],
        "treatments": [
            {"drug": "Albuterol", "line": "first_line", "notes": "Short-acting beta-2 agonist (SABA) for acute bronchodilation"},
            {"drug": "Budesonide", "line": "first_line", "notes": "Inhaled corticosteroid (ICS) cornerstone of maintenance anti-inflammatory control"},
            {"drug": "Fluticasone/Salmeterol", "line": "first_line", "notes": "ICS/LABA combination for moderate-to-severe persistent asthma"},
            {"drug": "Montelukast", "line": "second_line", "notes": "Leukotriene receptor antagonist for allergic asthma and exercise-induced symptoms"},
            {"drug": "Prednisone", "line": "second_line", "notes": "Short course oral systemic corticosteroid for acute severe exacerbations"}
        ]
    },
    {
        "name": "Chronic obstructive pulmonary disease (COPD)",
        "cui": "C0024117",
        "description": "Progressive, incompletely reversible airflow limitation caused by airway inflammation (chronic bronchitis) and alveolar destruction (emphysema), primarily driven by smoking.",
        "symptoms": [
            "Chronic productive cough",
            "Progressive exertional dyspnea",
            "Wheezing and chest tightness",
            "Barrel chest deformity",
            "Prolonged expiration",
            "Cyanosis in severe hypoxemia",
            "Frequent respiratory tract infections"
        ],
        "precautions": [
            "Smoking cessation is the single most effective intervention to slow disease progression",
            "Pulmonary rehabilitation and breathing exercise training",
            "Supplemental long-term oxygen therapy for resting hypoxemia (PaO2 < 55 mmHg)",
            "Prompt treatment of acute infective exacerbations with steroids and antibiotics",
            "Annual pneumococcal, COVID-19, and influenza immunization"
        ],
        "treatments": [
            {"drug": "Tiotropium", "line": "first_line", "notes": "Long-acting muscarinic antagonist (LAMA) reducing exacerbations"},
            {"drug": "Ipratropium", "line": "first_line", "notes": "Short-acting anticholinergic bronchodilator for acute symptom relief"},
            {"drug": "Albuterol", "line": "first_line", "notes": "Short-acting beta agonist for rapid relief of acute bronchospasm"},
            {"drug": "Fluticasone/Salmeterol", "line": "first_line", "notes": "ICS/LABA combination for patients with frequent exacerbations or high eosinophils"},
            {"drug": "Azithromycin", "line": "second_line", "notes": "Long-term prophylactic macrolide therapy in select frequent exacerbators"}
        ]
    },
    {
        "name": "Diabetes",
        "cui": "C0011860",
        "description": "Metabolic disorder characterized by persistent hyperglycemia resulting from insulin resistance, inadequate insulin secretion, or both.",
        "symptoms": [
            "Polyuria (excessive urination)",
            "Polydipsia (excessive thirst)",
            "Polyphagia (excessive hunger)",
            "Unexplained weight loss",
            "Blurred vision",
            "Peripheral neuropathy (numbness / tingling in feet)",
            "Slow-healing sores or ulcers",
            "Elevated HbA1c (>= 6.5%)"
        ],
        "precautions": [
            "Maintain target HbA1c < 7.0% (individualized based on hypoglycemia risk)",
            "Daily self-foot examination to prevent diabetic foot ulcers",
            "Annual dilated retinal exam, urine microalbumin check, and lipid panel",
            "Carry fast-acting glucose tablets for hypoglycemia awareness",
            "Consistent carbohydrate monitoring and daily physical activity"
        ],
        "treatments": [
            {"drug": "Metformin", "line": "first_line", "notes": "Biguanide reducing hepatic glucose output; cornerstone first-line monotherapy"},
            {"drug": "Empagliflozin", "line": "first_line", "notes": "SGLT2 inhibitor providing renal protection and cardiovascular risk reduction"},
            {"drug": "Semaglutide", "line": "first_line", "notes": "GLP-1 receptor agonist improving glycemic control and weight reduction"},
            {"drug": "Glipizide", "line": "second_line", "notes": "Sulfonylurea stimulating pancreatic insulin secretion"},
            {"drug": "Insulin Glargine", "line": "second_line", "notes": "Long-acting basal insulin for severe hyperglycemia"}
        ]
    },
    {
        "name": "Gastroesophageal reflux disease (GERD)",
        "cui": "C0017168",
        "description": "Chronic condition where stomach acid and contents flow back into the esophagus, causing mucosal irritation, heartburn, and potential esophageal injury.",
        "symptoms": [
            "Retrosternal heartburn (pyrosis)",
            "Acid regurgitation / sour taste in mouth",
            "Dysphagia (difficulty swallowing)",
            "Chronic dry cough or throat clearing",
            "Globus sensation (feeling of lump in throat)",
            "Epigastric discomfort",
            "Hoarseness / laryngitis"
        ],
        "precautions": [
            "Elevate head of bed by 6-8 inches during sleep",
            "Avoid eating within 3 hours prior to lying down",
            "Eliminate trigger foods (caffeine, chocolate, citrus, spicy foods, alcohol)",
            "Weight reduction for overweight patients",
            "Endoscopic evaluation if alarm symptoms present (dysphagia, weight loss, anemia)"
        ],
        "treatments": [
            {"drug": "Omeprazole", "line": "first_line", "notes": "Proton pump inhibitor (PPI) for 4-8 week healing and symptom suppression"},
            {"drug": "Pantoprazole", "line": "first_line", "notes": "PPI option with minimal CYP2C19 drug interactions (safe with clopidogrel)"},
            {"drug": "Famotidine", "line": "second_line", "notes": "H2-receptor antagonist for mild or on-demand reflux symptoms"}
        ]
    },
    {
        "name": "Osteoarthristis",
        "cui": "C0029408",
        "description": "Degenerative joint disease involving progressive breakdown of articular cartilage, subchondral bone remodeling, and joint stiffness.",
        "symptoms": [
            "Joint pain exacerbated by movement",
            "Morning joint stiffness lasting < 30 minutes",
            "Crepitus (grating sound on joint movement)",
            "Joint swelling / bony enlargement (Heberden and Bouchard nodes)",
            "Reduced joint range of motion",
            "Antalgic gait when weight-bearing joints affected"
        ],
        "precautions": [
            "Engage in low-impact aerobic exercise and quadriceps strengthening",
            "Weight management to decrease compressive forces on knee and hip joints",
            "Use assistive devices (canes, braces) to offload affected joints",
            "Limit long-term oral NSAIDs to avoid gastrointestinal and renal toxicity",
            "Apply local heat or cold packs for symptomatic relief"
        ],
        "treatments": [
            {"drug": "Acetaminophen", "line": "first_line", "notes": "Initial mild analgesic for localized mild osteoarthritis pain"},
            {"drug": "Diclofenac Gel", "line": "first_line", "notes": "Topical NSAID with high localized efficacy and minimal systemic absorption"},
            {"drug": "Ibuprofen", "line": "second_line", "notes": "Oral NSAID used at lowest effective dose for inflammatory flare-ups"},
            {"drug": "Celecoxib", "line": "second_line", "notes": "COX-2 selective NSAID offering improved gastrointestinal safety"}
        ]
    },
    {
        "name": "Urinary tract infection",
        "cui": "C0042029",
        "description": "Bacterial infection of the bladder (cystitis) or kidneys (pyelonephritis), commonly caused by uropathogenic Escherichia coli.",
        "symptoms": [
            "Dysuria (burning with urination)",
            "Urinary frequency and urgency",
            "Suprapubic pain / tenderness",
            "Cloudy or foul-smelling urine",
            "Hematuria (blood in urine)",
            "Costovertebral angle tenderness and fever (if pyelonephritis)"
        ],
        "precautions": [
            "Increase daily water intake to promote bacterial washout",
            "Complete the full prescribed course of antimicrobial therapy",
            "Urinate after sexual intercourse to clear potential pathogens",
            "Wipe from front to back to prevent fecal flora contamination",
            "Seek urgent evaluation if fever, flank pain, or vomiting develop"
        ],
        "treatments": [
            {"drug": "Nitrofurantoin", "line": "first_line", "notes": "First-line agent for uncomplicated bacterial cystitis"},
            {"drug": "Trimethoprim/Sulfamethoxazole", "line": "first_line", "notes": "First-line option where local E. coli resistance is < 20%"},
            {"drug": "Ciprofloxacin", "line": "second_line", "notes": "Fluoroquinolone reserved for complicated UTI or acute pyelonephritis"}
        ]
    }
]

# =============================================================================
# 2. DRUG DEFINITIONS (With classes & mechanisms)
# =============================================================================

DRUG_DEFINITIONS = [
    {"name": "Azithromycin", "drug_class": "Macrolide Antibiotic", "mechanism": "Inhibits bacterial protein synthesis via 50S ribosome", "dosage": "500mg daily", "cui": "C0052796"},
    {"name": "Amoxicillin", "drug_class": "Penicillin Antibiotic", "mechanism": "Inhibits bacterial cell wall peptidoglycan synthesis", "dosage": "500-875mg BID", "cui": "C0002645"},
    {"name": "Ceftriaxone", "drug_class": "3rd Gen Cephalosporin", "mechanism": "Inhibits bacterial cell wall synthesis", "dosage": "1-2g IV daily", "cui": "C0007546"},
    {"name": "Levofloxacin", "drug_class": "Fluoroquinolone Antibiotic", "mechanism": "Inhibits bacterial DNA gyrase and topoisomerase IV", "dosage": "500-750mg daily", "cui": "C0282386"},
    {"name": "Doxycycline", "drug_class": "Tetracycline Antibiotic", "mechanism": "Inhibits 30S ribosomal protein synthesis", "dosage": "100mg BID", "cui": "C0013090"},
    {"name": "Vancomycin", "drug_class": "Glycopeptide Antibiotic", "mechanism": "Inhibits cell wall peptidoglycan polymerization", "dosage": "15-20mg/kg IV q8-12h", "cui": "C0042313"},
    {"name": "Protamine Sulfate", "drug_class": "Heparin Antidote", "mechanism": "Forms inactive stable salt complex with acidic heparin", "dosage": "1mg per 100 units heparin", "cui": "C0033640"},
    {"name": "Vitamin K (Phytonadione)", "drug_class": "Coagulation Factor Co-factor", "mechanism": "Activates clotting factors II, VII, IX, X", "dosage": "5-10mg IV slow infusion", "cui": "C0031834"},
    {"name": "Prothrombin Complex Concentrate (Kcentra)", "drug_class": "4-Factor Prothrombin Complex", "mechanism": "Rapidly replaces depleted clotting factors II, VII, IX, X", "dosage": "25-50 units/kg IV", "cui": "C3539824"},
    {"name": "Tranexamic Acid (TXA)", "drug_class": "Antifibrinolytic Agent", "mechanism": "Competitively blocks plasminogen activation to prevent clot breakdown", "dosage": "1g IV over 10 min", "cui": "C0040645"},
    {"name": "Nicardipine", "drug_class": "Dihydropyridine CCB", "mechanism": "Blocks vascular calcium channels causing rapid arteriolar vasodilation", "dosage": "5-15mg/hr IV infusion", "cui": "C0028042"},
    {"name": "Labetalol", "drug_class": "Combined Alpha/Beta Blocker", "mechanism": "Antagonizes alpha-1 and beta-1/2 adrenergic receptors", "dosage": "10-20mg IV bolus", "cui": "C0022872"},
    {"name": "Mannitol", "drug_class": "Osmotic Diuretic", "mechanism": "Draws free water from brain parenchyma into vascular space", "dosage": "0.5-1g/kg IV bolus", "cui": "C0024765"},
    {"name": "Hypertonic Saline (3%)", "drug_class": "Hyperosmolar Agent", "mechanism": "Establishes osmotic gradient reducing intracranial cerebral edema", "dosage": "250mL IV bolus", "cui": "C0037494"},
    {"name": "Levetiracetam (Keppra)", "drug_class": "Anticonvulsant", "mechanism": "Binds SV2A synaptic vesicle protein preventing neurotransmitter release", "dosage": "500-1500mg BID", "cui": "C0392742"},
    {"name": "Aspirin", "drug_class": "Antiplatelet / NSAID", "mechanism": "Irreversibly inhibits cyclooxygenase-1 (COX-1) blocking thromboxane A2", "dosage": "81-325mg daily", "cui": "C0004057"},
    {"name": "Clopidogrel", "drug_class": "P2Y12 ADP Receptor Antagonist", "mechanism": "Irreversibly inhibits platelet P2Y12 adenosine diphosphate receptors", "dosage": "75mg daily (300-600mg load)", "cui": "C0070166"},
    {"name": "Nitroglycerin", "drug_class": "Nitrate Vasodilator", "mechanism": "Releases nitric oxide causing coronary and venous smooth muscle relaxation", "dosage": "0.4mg SL q5min or IV titration", "cui": "C0028128"},
    {"name": "Atorvastatin", "drug_class": "HMG-CoA Reductase Inhibitor (Statin)", "mechanism": "Inhibits cholesterol synthesis and upregulates hepatic LDL receptors", "dosage": "40-80mg daily", "cui": "C0286651"},
    {"name": "Metoprolol", "drug_class": "Beta-1 Selective Adrenergic Blocker", "mechanism": "Selectively inhibits cardiac beta-1 receptors reducing heart rate and contractility", "dosage": "25-100mg daily", "cui": "C0025859"},
    {"name": "Metoprolol Succinate", "drug_class": "Beta-1 Selective Blocker (Extended Release)", "mechanism": "Sustained beta-1 blockade reducing cardiac workload and mortality", "dosage": "25-200mg daily", "cui": "C0025859"},
    {"name": "Carvedilol", "drug_class": "Non-selective Beta & Alpha-1 Blocker", "mechanism": "Combined adrenergic blockade with antioxidant properties", "dosage": "3.125-25mg BID", "cui": "C0071012"},
    {"name": "Heparin", "drug_class": "Parenteral Anticoagulant", "mechanism": "Potentiates antithrombin III activity against thrombin (IIa) and Factor Xa", "dosage": "Weight-based IV infusion", "cui": "C0019134"},
    {"name": "Warfarin", "drug_class": "Vitamin K Antagonist", "mechanism": "Inhibits vitamin K epoxide reductase inhibiting factors II, VII, IX, X", "dosage": "2-10mg daily (INR guided)", "cui": "C0043031"},
    {"name": "Alteplase", "drug_class": "Recombinant Tissue Plasminogen Activator (tPA)", "mechanism": "Converts plasminogen to plasmin causing direct fibrin clot lysis", "dosage": "0.9mg/kg IV (max 90mg)", "cui": "C0039454"},
    {"name": "Lisinopril", "drug_class": "ACE Inhibitor", "mechanism": "Inhibits conversion of angiotensin I to angiotensin II", "dosage": "10-40mg daily", "cui": "C0065374"},
    {"name": "Losartan", "drug_class": "Angiotensin II Receptor Blocker (ARB)", "mechanism": "Selectively blocks angiotensin II type 1 (AT1) receptors", "dosage": "50-100mg daily", "cui": "C0126174"},
    {"name": "Amlodipine", "drug_class": "Dihydropyridine Calcium Channel Blocker", "mechanism": "Inhibits transmembrane calcium influx in arterial vascular smooth muscle", "dosage": "5-10mg daily", "cui": "C0051696"},
    {"name": "Furosemide", "drug_class": "Loop Diuretic", "mechanism": "Inhibits Na-K-2Cl cotransporters in the thick ascending limb of Henle", "dosage": "20-80mg daily", "cui": "C0016860"},
    {"name": "Spironolactone", "drug_class": "Aldosterone Receptor Antagonist (K-sparing)", "mechanism": "Competitively antagonizes aldosterone receptors in distal renal tubules", "dosage": "25-50mg daily", "cui": "C0037982"},
    {"name": "Hydrochlorothiazide", "drug_class": "Thiazide Diuretic", "mechanism": "Inhibits sodium and chloride reabsorption in the distal convoluted tubule", "dosage": "12.5-25mg daily", "cui": "C0020261"},
    {"name": "Empagliflozin", "drug_class": "SGLT2 Inhibitor", "mechanism": "Inhibits renal sodium-glucose cotransporter 2 increasing glucosuria", "dosage": "10-25mg daily", "cui": "C3814421"},
    {"name": "Sacubitril/Valsartan", "drug_class": "Angiotensin Receptor-Neprilysin Inhibitor (ARNI)", "mechanism": "Inhibits neprilysin to augment natriuretic peptides and blocks AT1 receptors", "dosage": "24/26mg to 97/103mg BID", "cui": "C4073384"},
    {"name": "Albuterol", "drug_class": "Short-Acting Beta-2 Agonist (SABA)", "mechanism": "Stimulates adenylate cyclase in bronchial smooth muscle causing relaxation", "dosage": "90-180mcg inhaled q4-6h PRN", "cui": "C0001927"},
    {"name": "Ipratropium", "drug_class": "Short-Acting Muscarinic Antagonist (SAMA)", "mechanism": "Antagonizes acetylcholine M3 receptors in bronchial smooth muscle", "dosage": "2 inhalations (34mcg) QID", "cui": "C0022067"},
    {"name": "Tiotropium", "drug_class": "Long-Acting Muscarinic Antagonist (LAMA)", "mechanism": "Prolonged inhibition of airway M3 receptors producing 24h bronchodilation", "dosage": "18mcg inhaled once daily", "cui": "C0717458"},
    {"name": "Budesonide", "drug_class": "Inhaled Corticosteroid (ICS)", "mechanism": "Potent topical glucocorticoid anti-inflammatory action in airways", "dosage": "180-720mcg inhaled BID", "cui": "C0006363"},
    {"name": "Fluticasone/Salmeterol", "drug_class": "ICS / LABA Combination", "mechanism": "Dual anti-inflammatory and sustained beta-2 bronchodilation", "dosage": "100/50 - 500/50mcg BID", "cui": "C0876118"},
    {"name": "Montelukast", "drug_class": "Leukotriene Receptor Antagonist (LTRA)", "mechanism": "Antagonizes cysteinyl leukotriene CysLT1 receptors", "dosage": "10mg nightly", "cui": "C0245525"},
    {"name": "Prednisone", "drug_class": "Systemic Glucocorticoid", "mechanism": "Suppresses inflammatory cytokines and immune cell activation", "dosage": "40-60mg daily x5-7 days", "cui": "C0032952"},
    {"name": "Metformin", "drug_class": "Biguanide Antidiabetic", "mechanism": "Activates AMPK suppressing hepatic gluconeogenesis", "dosage": "500-1000mg BID", "cui": "C0025598"},
    {"name": "Semaglutide", "drug_class": "GLP-1 Receptor Agonist", "mechanism": "Increases glucose-dependent insulin secretion and slows gastric emptying", "dosage": "0.5-2.0mg SC weekly", "cui": "C4078864"},
    {"name": "Glipizide", "drug_class": "Sulfonylurea", "mechanism": "Closes ATP-sensitive K+ channels on pancreatic beta cells stimulating insulin release", "dosage": "5-20mg daily", "cui": "C0017646"},
    {"name": "Omeprazole", "drug_class": "Proton Pump Inhibitor (PPI)", "mechanism": "Irreversibly inhibits parietal cell H+/K+ ATPase enzyme", "dosage": "20-40mg daily", "cui": "C0028978"},
    {"name": "Pantoprazole", "drug_class": "Proton Pump Inhibitor (PPI)", "mechanism": "Inhibits gastric acid pump with minimal CYP2C19 interaction", "dosage": "40mg daily", "cui": "C0070179"},
    {"name": "Famotidine", "drug_class": "Histamine H2-Receptor Antagonist", "mechanism": "Competitively blocks H2 receptors on gastric parietal cells", "dosage": "20-40mg daily", "cui": "C0015620"},
    {"name": "Acetaminophen", "drug_class": "Centrally Acting Analgesic / Antipyretic", "mechanism": "Inhibits central prostaglandin synthesis and modulates endocannabinoid pathways", "dosage": "500-1000mg q6h (max 3g/day)", "cui": "C0000970"},
    {"name": "Ibuprofen", "drug_class": "Non-Selective NSAID", "mechanism": "Non-selectively inhibits COX-1 and COX-2 enzymes", "dosage": "400-800mg TID (with food)", "cui": "C0020740"},
    {"name": "Celecoxib", "drug_class": "COX-2 Selective NSAID", "mechanism": "Selectively inhibits COX-2 sparing gastroprotective COX-1 prostaglandins", "dosage": "100-200mg daily", "cui": "C0591522"},
    {"name": "Diclofenac Gel", "drug_class": "Topical NSAID", "mechanism": "Localized inhibition of joint tissue prostaglandin synthesis", "dosage": "2-4g applied QID", "cui": "C0012084"},
    {"name": "Nitrofurantoin", "drug_class": "Nitrofuran Antibacterial", "mechanism": "Inactivates bacterial ribosomal proteins and metabolic enzymes", "dosage": "100mg BID x5 days", "cui": "C0028156"},
    {"name": "Trimethoprim/Sulfamethoxazole", "drug_class": "Folate Synthesis Antagonist", "mechanism": "Sequential inhibition of dihydrofolate reductase and dihydropteroate synthase", "dosage": "1 DS tablet (160/800mg) BID x3 days", "cui": "C0041042"},
    {"name": "Ciprofloxacin", "drug_class": "Fluoroquinolone Antibacterial", "mechanism": "Inhibits bacterial DNA gyrase and topoisomerase IV", "dosage": "250-500mg BID", "cui": "C0008809"}
]

# =============================================================================
# 3. CONTRAINDICATIONS
# =============================================================================

CONTRAINDICATIONS_DATA = [
    # Hemorrhage / Bleeding contraindications
    {"drug": "Heparin", "condition": "Heart Hemorrhage", "severity": "major", "reason": "Anticoagulation exacerbates active pericardial bleeding and cardiac tamponade"},
    {"drug": "Warfarin", "condition": "Heart Hemorrhage", "severity": "major", "reason": "Vitamin K antagonism worsens acute hemorrhage and impairs surgical hemostasis"},
    {"drug": "Aspirin", "condition": "Heart Hemorrhage", "severity": "major", "reason": "Irreversible platelet inhibition promotes persistent hemopericardium"},
    {"drug": "Clopidogrel", "condition": "Heart Hemorrhage", "severity": "major", "reason": "P2Y12 inhibition increases severe bleeding risk in active cardiac hemorrhage"},
    {"drug": "Alteplase", "condition": "Heart Hemorrhage", "severity": "major", "reason": "Fibrinolysis causes catastrophic worsening of acute pericardial hemorrhage"},
    {"drug": "Heparin", "condition": "Paralysis (brain hemorrhage)", "severity": "major", "reason": "Anticoagulation promotes hematoma expansion in acute intracerebral hemorrhage"},
    {"drug": "Warfarin", "condition": "Paralysis (brain hemorrhage)", "severity": "major", "reason": "Anticoagulants are strictly contraindicated in acute intracranial bleeding"},
    {"drug": "Aspirin", "condition": "Paralysis (brain hemorrhage)", "severity": "major", "reason": "Antiplatelets worsen brain hematoma growth and intracranial pressure"},
    {"drug": "Clopidogrel", "condition": "Paralysis (brain hemorrhage)", "severity": "major", "reason": "Antiplatelet therapy increases mortality in acute intracerebral hemorrhage"},
    {"drug": "Alteplase", "condition": "Paralysis (brain hemorrhage)", "severity": "major", "reason": "Thrombolytic therapy is absolutely contraindicated in hemorrhagic stroke"},
    
    # NSAID contraindications
    {"drug": "Ibuprofen", "condition": "Heart failure", "severity": "major", "reason": "NSAIDs cause renal vasoconstriction, sodium retention, and acute heart failure decompensation"},
    {"drug": "Celecoxib", "condition": "Heart failure", "severity": "major", "reason": "COX-2 inhibitors worsen fluid overload and increase cardiovascular morbidity in heart failure"},
    {"drug": "Ibuprofen", "condition": "Gastroesophageal reflux disease (GERD)", "severity": "moderate", "reason": "NSAIDs impair gastric mucosal defense and exacerbate acid-induced irritation"},
    
    # Asthma contraindications
    {"drug": "Aspirin", "condition": "Bronchial Asthma", "severity": "major", "reason": "May trigger life-threatening bronchospasm in aspirin-exacerbated respiratory disease (AERD)"},
    {"drug": "Ibuprofen", "condition": "Bronchial Asthma", "severity": "moderate", "reason": "Non-selective COX inhibition can provoke bronchoconstriction in asthmatic patients"},
    
    # Diabetes contraindications
    {"drug": "Prednisone", "condition": "Diabetes", "severity": "moderate", "reason": "Systemic corticosteroids induce severe hepatic insulin resistance and acute hyperglycemia"}
]

# =============================================================================
# 4. DRUG-DRUG INTERACTIONS
# =============================================================================

INTERACTIONS_DATA = [
    {"drug1": "Warfarin", "drug2": "Aspirin", "severity": "major", "effect": "Synergistic antiplatelet and anticoagulant effect dramatically increases severe bleeding risk"},
    {"drug1": "Warfarin", "drug2": "Ciprofloxacin", "severity": "major", "effect": "Ciprofloxacin inhibits CYP1A2/CYP3A4 metabolism of Warfarin, causing dangerous INR elevation"},
    {"drug1": "Warfarin", "drug2": "Azithromycin", "severity": "moderate", "effect": "Macrolides alter gut flora and may potentiate warfarin anticoagulation"},
    {"drug1": "Clopidogrel", "drug2": "Omeprazole", "severity": "major", "effect": "Omeprazole competitively inhibits CYP2C19, reducing conversion of clopidogrel to its active metabolite"},
    {"drug1": "Lisinopril", "drug2": "Spironolactone", "severity": "major", "effect": "Combined ACE inhibitor and aldosterone antagonist therapy significantly increases risk of life-threatening hyperkalemia"},
    {"drug1": "Lisinopril", "drug2": "Ibuprofen", "severity": "moderate", "effect": "NSAIDs blunt antihypertensive efficacy of ACE inhibitors and precipitate acute renal impairment"},
    {"drug1": "Metoprolol", "drug2": "Amiodarone", "severity": "major", "effect": "Additive negative chronotropic and dromotropic effects increase risk of severe bradycardia and AV block"},
    {"drug1": "Azithromycin", "drug2": "Levofloxacin", "severity": "major", "effect": "Concurrent use of QT-prolonging agents significantly increases risk of Torsades de Pointes arrhythmia"},
    {"drug1": "Albuterol", "drug2": "Metoprolol", "severity": "moderate", "effect": "Beta blockers antagonize the bronchodilating effect of beta-2 agonists"}
]


def populate_comprehensive_knowledge_graph():
    print("=" * 70)
    print("[KG] Populating Comprehensive Knowledge Graph in Neo4j")
    print("=" * 70)
    print(f"Target URI: {NEO4J_URI}")

    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD))

    with driver.session() as session:
        # 1. Create Constraints / Indexes for speed & uniqueness
        print("\n[KG] Setting up indexes and constraints...")
        constraints = [
            "CREATE CONSTRAINT disease_name_unique IF NOT EXISTS FOR (d:Disease) REQUIRE d.name IS UNIQUE",
            "CREATE CONSTRAINT symptom_name_unique IF NOT EXISTS FOR (s:Symptom) REQUIRE s.name IS UNIQUE",
            "CREATE CONSTRAINT precaution_name_unique IF NOT EXISTS FOR (p:Precaution) REQUIRE p.name IS UNIQUE",
            "CREATE CONSTRAINT drug_name_unique IF NOT EXISTS FOR (dr:Drug) REQUIRE dr.name IS UNIQUE",
            "CREATE CONSTRAINT condition_name_unique IF NOT EXISTS FOR (c:Condition) REQUIRE c.name IS UNIQUE",
        ]
        for query in constraints:
            try:
                session.run(query)
            except Exception as e:
                print(f"  Note on constraint: {e}")

        # 2. Ingest Drugs
        print(f"\n[KG] Ingesting {len(DRUG_DEFINITIONS)} Drug nodes...")
        for drug in DRUG_DEFINITIONS:
            session.run("""
                MERGE (d:Drug {name: $name})
                SET d.drug_class = $drug_class,
                    d.mechanism = $mechanism,
                    d.common_dosage = $dosage,
                    d.cui = $cui
            """, name=drug["name"], drug_class=drug["drug_class"],
                 mechanism=drug["mechanism"], dosage=drug["dosage"], cui=drug.get("cui", ""))
        print(f"  * {len(DRUG_DEFINITIONS)} Drug nodes merged successfully")

        # 3. Ingest Diseases, Symptoms, Precautions, Treatments
        print(f"\n[KG] Ingesting {len(DISEASES_DATA)} Disease nodes with Symptoms, Precautions, Treatments...")
        for disease in DISEASES_DATA:
            # Merge Disease
            session.run("""
                MERGE (d:Disease {name: $name})
                SET d.description = $description,
                    d.cui = $cui
            """, name=disease["name"], description=disease["description"], cui=disease["cui"])

            # Also ensure Condition node with same name exists for contraindication matching
            session.run("""
                MERGE (c:Condition {name: $name})
            """, name=disease["name"])

            # Merge Symptoms
            for symptom_text in disease["symptoms"]:
                session.run("""
                    MATCH (d:Disease {name: $d_name})
                    MERGE (s:Symptom {name: $s_name})
                    MERGE (d)-[:HAS_SYMPTOM]->(s)
                """, d_name=disease["name"], s_name=symptom_text)

            # Merge Precautions
            for precaution_text in disease["precautions"]:
                session.run("""
                    MATCH (d:Disease {name: $d_name})
                    MERGE (p:Precaution {name: $p_name})
                    MERGE (d)-[:HAS_PRECAUTION]->(p)
                """, d_name=disease["name"], p_name=precaution_text)

            # Merge Treatments (TREATS)
            for treat in disease.get("treatments", []):
                session.run("""
                    MATCH (dr:Drug {name: $drug_name})
                    MATCH (d:Disease {name: $d_name})
                    MERGE (dr)-[r:TREATS]->(d)
                    SET r.line = $line,
                        r.notes = $notes
                """, drug_name=treat["drug"], d_name=disease["name"],
                     line=treat["line"], notes=treat.get("notes", ""))

        print(f"  * Diseases and relations merged successfully")

        # 4. Ingest Contraindications
        print(f"\n[KG] Ingesting {len(CONTRAINDICATIONS_DATA)} Contraindication relationships...")
        for c in CONTRAINDICATIONS_DATA:
            session.run("""
                MATCH (dr:Drug {name: $drug_name})
                MERGE (cond:Condition {name: $condition})
                MERGE (dr)-[r:CONTRAINDICATED_WITH]->(cond)
                SET r.severity = $severity,
                    r.reason = $reason
            """, drug_name=c["drug"], condition=c["condition"],
                 severity=c["severity"], reason=c["reason"])

            # If a Disease node with this condition name exists, also link directly
            session.run("""
                MATCH (dr:Drug {name: $drug_name})
                MATCH (d:Disease {name: $condition})
                MERGE (dr)-[r:CONTRAINDICATED_WITH]->(d)
                SET r.severity = $severity,
                    r.reason = $reason
            """, drug_name=c["drug"], condition=c["condition"],
                 severity=c["severity"], reason=c["reason"])

        print(f"  * Contraindications merged successfully")

        # 5. Ingest Drug-Drug Interactions
        print(f"\n[KG] Ingesting {len(INTERACTIONS_DATA)} Drug-Drug Interactions...")
        for ix in INTERACTIONS_DATA:
            session.run("""
                MATCH (d1:Drug {name: $drug1})
                MATCH (d2:Drug {name: $drug2})
                MERGE (d1)-[r:INTERACTS_WITH]-(d2)
                SET r.severity = $severity,
                    r.effect = $effect
            """, drug1=ix["drug1"], drug2=ix["drug2"],
                 severity=ix["severity"], effect=ix["effect"])

        print(f"  * Interactions merged successfully")

        # 6. Summary stats
        labels = session.run("CALL db.labels()").data()
        rel_types = session.run("CALL db.relationshipTypes()").data()
        counts = session.run("MATCH (n) RETURN count(n) AS node_count").single()["node_count"]
        rel_count = session.run("MATCH ()-[r]->() RETURN count(r) AS rel_count").single()["rel_count"]

        print("\n" + "=" * 70)
        print("[KG] KNOWLEDGE GRAPH POPULATION COMPLETE")
        print("=" * 70)
        print(f"Total Nodes: {counts}")
        print(f"Total Relationships: {rel_count}")
        print(f"Labels: {[l.get('label') for l in labels]}")
        print(f"Relationship Types: {[r.get('relationshipType') for r in rel_types]}")
        print("=" * 70)

    driver.close()

if __name__ == "__main__":
    populate_comprehensive_knowledge_graph()
