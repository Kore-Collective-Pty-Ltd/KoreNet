"""Build ten source-linked, programme-wide AFRA-AID editorial infographics."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import pymupdf
from PIL import Image

import make_citizen_campaign as campaign


ROOT = campaign.ROOT
OUT = ROOT / "exports" / "programme_infographics"
SOURCES = {
    **campaign.SOURCES,
    "F": "08_Financial_Models/MODEL_GOVERNANCE.md",
    "O": "29_Operations/OPERATIONS_MANUAL.md",
    "P": "30_Policies/DATA_PROTECTION_POLICY.md",
}

BOARDS = [
    {
        "name": "01_the_complete_citizen_package", "title": "A foundation for everyday life.",
        "theme": "The complete citizen package", "mode": "network", "dark": True, "sources": "U C I H E",
        "intro": "Income, care, learning and access belong in one conversation. The proposal connects personal support with the local systems that make services possible.",
        "nodes": [("INCOME", "US$500 proposed monthly UBI\nWithin an eligible cohort"),
                  ("HEALTHCARE", "Covered care, free at delivery\nQualified local providers"),
                  ("EDUCATION", "Covered learning, free at delivery\nLocally recognised provision"),
                  ("PROGRAMME PASSPORT", "Proposed service-access concept\nNot a travel document")],
        "caption": "Connections show the proposed service design, not measured impact or an automatic entitlement to every service.",
        "sections": [
            ("A monthly income foundation", "The package proposes US$500 per eligible person per month. Within the eligible cohort, support would not depend on work, recruitment or participation in optional training. The adopted local amount, exchange-rate basis, start date and funded duration must be published before enrolment."),
            ("Care and education without service charges", "Free means the covered package is free at the point of delivery. Local schedules would identify included services, exclusions, providers and available places. A programme logo is not evidence of a booked appointment, recognised qualification or unrestricted worldwide coverage."),
            ("The community around the individual", "Housing, food systems, livelihoods, infrastructure, digital inclusion and climate resilience are wider programme areas. These connect to everyday needs but do not create a promise of a free house, device, job, land allocation or additional cash payment for every person."),
            ("Access with dignity", "The design calls for accessible information, proportionate identity checks, confidential records and fair review of decisions. Membership is proposed as free under the Charter. The passport concept would support programme access; it does not itself confer citizenship or border-crossing rights.")],
        "table": [("Citizen question", "What the proposal can honestly say"),
                  ("What is the amount?", "US$500 monthly is the proposed benefit, not an adopted payment schedule."),
                  ("Is everything included?", "Coverage and eligibility must be stated for each local service."),
                  ("Can I join today?", "This publication does not announce enrolment or provide an application channel.")],
    },
    {
        "name": "02_the_citizen_journey", "title": "From enquiry to ongoing support.",
        "theme": "One journey, several services", "mode": "flow", "sources": "U C I H E O",
        "intro": "A clear route matters as much as the benefit itself. Income, healthcare and education require connected administration without making one optional service a condition of another.",
        "nodes": [("01 / UNDERSTAND", "Read local terms\nAsk questions without commitment"),
                  ("02 / ASSESS", "Check published eligibility\nRequest accessible assistance"),
                  ("03 / CONNECT", "Confirm the service decision\nArrange provider or account access"),
                  ("04 / CONTINUE", "Track support and changes\nCorrect records or seek review")],
        "caption": "An enquiry is not enrolment. An administrative approval is not a bank credit, treatment outcome or learning achievement.",
        "sections": [
            ("Start with understandable terms", "People need the location, eligibility rules, covered services, costs and complaint route before deciding whether to apply. Proposed assisted, telephone and offline access should complement digital access where available. No actual contact point or live application process is established by this graphic."),
            ("Verify fairly, collect proportionately", "Assess the evidence required for the specific service. A missing document should lead to a reasoned pending decision or an approved alternative-evidence route, not an accusation. Shared names, addresses or phones alone do not establish that two records identify the same person."),
            ("Keep the pathways separate", "UBI administration would verify the individual's receiving arrangement. Healthcare coordination would seek provider acceptance of a referral. Education would establish an available place and recognised course scope. These decisions may be connected administratively, but their evidence and responsible professionals remain different."),
            ("Make support understandable over time", "Communicate decisions, next steps and material changes in an accessible form. Preserve corrections and unresolved cases rather than silently closing them. People should be able to question an adverse decision, withdraw from optional activity and refuse optional research without losing unrelated support.")],
        "table": [("Stage", "Evidence that would be needed"),
                  ("Before intake", "Published local terms, responsible staff, safeguards and funded service scope."),
                  ("Before delivery", "A recorded eligibility decision plus service-specific readiness confirmation."),
                  ("After delivery", "Source evidence of receipt, provider handover or assessed learning, as applicable.")],
    },
    {
        "name": "03_how_funding_connects_to_benefits", "title": "A promise needs a funding basis.",
        "theme": "Income, care and learning sustainability", "mode": "flow", "dark": True, "sources": "U C I F",
        "intro": "A proposed US$500 benefit is a design choice. Sustaining income alongside healthcare, education and operating costs requires a separate, evidenced funding decision.",
        "nodes": [("PROTECT CORPUS", "Keep capital distinct\nDo not relabel it as yield"),
                  ("VERIFY YIELD", "Identify eligible realised income\nCheck restrictions and costs"),
                  ("TEST COMMITMENTS", "Assess the full funded horizon\nInclude services and delivery costs"),
                  ("RECONCILE", "Match approval to source evidence\nRe-test before the next period")],
        "caption": "This is a funding-control diagram, not a claim that an endowment, return, balance or approved budget has been verified.",
        "sections": [
            ("The arithmetic citizens can inspect", "At the proposed amount, twelve months would be US$500 x 12 = US$6,000 per eligible person. That is an illustration, not a promised year of payments. It excludes service costs and does not establish a programme budget, beneficiary count or required capital."),
            ("What the Charter requires", "The Charter requires UBI to come from investment yield, not corpus, borrowing or new participant contributions. If yield is insufficient, payments reduce or pause under its stated rule. This risk must remain visible alongside the proposed headline amount, not hidden in financial documentation."),
            ("A complete commitment costs more than cash", "Planning must account for covered healthcare, education, accessibility, verification, safeguarding, administration and continuity. Allocations cannot be counted twice across services. Restricted funds remain restricted; a pledge, asset valuation or internal balance does not by itself establish spendable resources."),
            ("The missing decisions are material", "Model governance leaves controlling investment inputs subject to an approved policy and source evidence. This campaign introduces no return assumption, target corpus or populated financial forecast. Before a cohort is enrolled, the stated commitment horizon requires an affordability review and independent verification.")],
        "table": [("Do not confuse", "Required distinction"),
                  ("US$6,000 illustration / commitment", "Simple multiplication is not proof that twelve payments are funded."),
                  ("Pledge / available cash", "Use source records, restrictions and reconciliation, not fundraising intent."),
                  ("Payment sent / person credited", "Provider acceptance and individual receipt are different evidence states.")],
    },
    {
        "name": "04_passport_access_and_privacy", "title": "Connect services. Limit exposure.",
        "theme": "The sovereign programme passport concept", "mode": "layers", "sources": "U C P I H E",
        "intro": "A programme passport could help people navigate income, care and education. It should not become a reason to collect every part of a person's life in one place.",
        "nodes": [("PERSON", "Understand the purpose\nAsk for assistance or correction"),
                  ("PROGRAMME ACCESS", "Proportionate identity linkage\nService-specific eligibility"),
                  ("LOCAL PROVIDERS", "Clinical and learning responsibilities\nOnly the necessary handover"),
                  ("INDEPENDENT REVIEW", "Audit access and decisions\nProtect confidential information")],
        "caption": "Proposed design boundaries only. No credential is issued here; no government identity, visa, citizenship or travel right is created.",
        "sections": [
            ("A service-access concept, not a border pass", "A sovereign programme passport is part of the proposed offering. This collection presents it as a programme-access concept. Issuer, recognition, verification method and implementation require decisions; the name does not establish legal nationality, diplomatic status or permission to cross a border."),
            ("Separate the purpose of each record", "UBI needs relevant eligibility and account-control evidence. Care records belong under clinical confidentiality arrangements. Education needs appropriate learner and assessment records. The design should exchange the minimum needed for each authorised purpose, rather than treating a shared identifier as permission for unrestricted access."),
            ("Privacy is part of the benefit", "Explain the purpose, required information, retention and correction route before collection. Optional research needs a separate assessment and must not become a benefit condition. The source data policy prohibits a central beneficiary register by design; this passport concept does not override that constraint."),
            ("Keep a human route open", "People may need assisted access, a way to correct mistaken linkage, or review of a disputed decision. A lost credential or unavailable device should have a reviewed recovery process. This graphic proposes those requirements; it does not assert that recovery systems or reporting channels are live.")],
        "table": [("Connection", "Boundary that must remain"),
                  ("Income + identity", "Verify receiving-account control without obtaining passwords, PINs or private keys."),
                  ("Care + education", "Do not share diagnoses or sensitive learner records merely because services connect."),
                  ("Membership + passport", "Free membership does not establish passport fees, legal recognition or travel rights.")],
    },
    {
        "name": "05_support_across_life_stages", "title": "Different needs. Connected support.",
        "theme": "Children, learners, adults and households", "mode": "matrix", "sources": "U C I H E P",
        "intro": "The same household may need healthcare, learning, income stability and accessible services. A coherent programme coordinates those needs without assuming everyone qualifies for every benefit.",
        "nodes": [("CHILDREN", "Safe learning environments\nAppropriate care and protection"),
                  ("YOUNG PEOPLE", "Study and skills pathways\nConfidential, accessible support"),
                  ("ADULTS", "Income and voluntary opportunities\nCare, learning and household needs"),
                  ("PEOPLE NEEDING SUPPORT", "Accessible information and services\nLocally reviewed assistance")],
        "caption": "Life stages are planning lenses, not approved age bands, household multipliers or an adopted eligibility schedule.",
        "sections": [
            ("A family is not a funding formula", "The US$500 proposal is per eligible person, not an approved household allocation. This collection does not multiply the amount by a family size or assume children qualify. Age, residence, cohort rules and any supported account arrangements need explicit local adoption and safeguarding review."),
            ("Learning and care reinforce the design", "Planning can connect provider access, educational continuity and practical accommodations. Clinical decisions remain with qualified health providers, while education recognition rests with the appropriate authority. A referral or attendance record alone does not demonstrate that health improved or that learning occurred."),
            ("Participation should not be coercive", "Employment pathways, enterprise support, skills training and optional research should not be presented as conditions for UBI within its eligible cohort. Choosing one service should not automatically authorise another use of a person's data. Clear separate notices help people make informed decisions."),
            ("Design for people who face barriers", "Consider language, disability, care responsibilities, distance and low connectivity when reviewing access. These are design considerations, not verified local prevalence findings. Ask communities safely what assistance would help, fund the adopted accommodations, and test the service route before advertising it as available.")],
        "table": [("Across the household", "What must be explicit"),
                  ("Income", "Who is eligible, who controls the receiving arrangement and what period is funded."),
                  ("Care and learning", "Covered services, safe providers, available places and continuity responsibilities."),
                  ("Assisted participation", "A lawful, proportionate support arrangement that protects the person's interests.")],
    },
    {
        "name": "06_the_community_around_the_benefit", "title": "Build the conditions for access.",
        "theme": "Housing, food, livelihoods and infrastructure", "mode": "network", "sources": "U C O H E",
        "intro": "Cash and services do not operate in isolation. The wider programme includes the places, systems and opportunities that people rely on to reach care, learn and live with dignity.",
        "nodes": [("LIVING CONDITIONS", "Housing and habitability\nWater, sanitation and safe access"),
                  ("FOOD + LIVELIHOODS", "Agriculture and enterprise planning\nVoluntary employment pathways"),
                  ("SERVICE FOUNDATIONS", "Infrastructure and local capacity\nConnections to care and learning"),
                  ("RESILIENCE + INCLUSION", "Digital access and accessibility\nEnvironmental and climate planning")],
        "caption": "These are programme domains and possible connections, not a funded construction map or quantified economic-impact forecast.",
        "sections": [
            ("Housing requires more than construction", "The Charter calls for lawful land rights, building and planning compliance, consented arrangements, habitability and funded lifecycle maintenance. Housing terms must be written and understandable. The citizen package does not promise a free house, specific tenure or occupation of a particular site."),
            ("Livelihoods must remain voluntary", "Enterprise, procurement, agriculture and employment pathways can be explored alongside the income proposal. Their design should distinguish training, support, a job offer and an actual job outcome. No business success, purchase contract, land allocation or employment result is guaranteed by participation."),
            ("Infrastructure connects the service journey", "Local planning should examine the practical route to healthcare and education, including facilities, connectivity and accessible delivery. A national average cannot establish a province's needs. Site selection, local baselines, permissions, costs and accountable providers require suitable records and review."),
            ("Fund the service after opening day", "A facility or digital system needs staffing, maintenance, operating resources and a continuity plan. Environmental and social review should precede affected works. A project should not be described as complete solely because an asset was built while the service people need remains unavailable.")],
        "table": [("Planning area", "Not an automatic personal entitlement"),
                  ("Housing + infrastructure", "No guaranteed home, utilities allowance or completed facility is asserted."),
                  ("Food + employment", "No guaranteed food payment, farm allocation or job is asserted."),
                  ("Digital + climate", "No guaranteed device, connection or measured climate benefit is asserted.")],
    },
    {
        "name": "07_coordinating_cash_care_and_learning", "title": "Three pathways. Clear handovers.",
        "theme": "How delivery would stay connected", "mode": "lanes", "dark": True, "sources": "U C I H E O",
        "intro": "A joined-up citizen experience does not mean one organisation makes every decision. Payment, clinical and education responsibilities need distinct evidence and accountable handovers.",
        "nodes": [("INCOME PATHWAY", "Eligibility > account control > receipt\nFinance and provider evidence"),
                  ("CARE PATHWAY", "Access > referral > accepted handover\nClinical responsibility stays local"),
                  ("LEARNING PATHWAY", "Place > instruction > assessment\nRecognition verified separately"),
                  ("SHARED SUPPORT", "Information > corrections > review\nAccess and privacy across pathways")],
        "caption": "Arrows describe proposed administrative sequences. They do not indicate that a payment, appointment or enrolment has occurred.",
        "sections": [
            ("Separate approval from fulfilment", "An income approval does not prove a person was credited. A referral sent does not prove a provider accepted responsibility. An education enrolment does not establish assessment or achievement. Report the actual stage with source evidence rather than upgrading administrative progress into a citizen outcome."),
            ("Name the next responsible person", "Each open case needs a current state, an accountable owner and a next action. A sending team should follow up until the receiving team accepts the handover. If a provider declines or evidence is missing, keep the issue visible with an explanation and appropriate escalation."),
            ("Do not merge sensitive records", "Connected administration should not become unrestricted clinical or learner-data sharing. Specify what is needed for each handover, the lawful basis and who may see it. Where continuity can be coordinated without a diagnosis or detailed assessment record, avoid collecting those details centrally."),
            ("Close the loop with the citizen", "Explain what was decided, what happens next and how to ask for review. Service interruptions need a responsible response and continuity arrangement. A case should not be called resolved merely because a message was sent, an invoice was processed or a time target expired.")],
        "table": [("Shared experience", "Separate professional responsibility"),
                  ("A single understandable explanation", "Finance verifies obligations and receipts; it does not make care decisions."),
                  ("Coordinated follow-up", "Qualified providers own diagnosis, treatment and clinical handover."),
                  ("A clear review route", "Education providers and recognised bodies own teaching and award requirements.")],
    },
    {
        "name": "08_rights_safeguards_and_accountability", "title": "Protection belongs inside the offer.",
        "theme": "Dignity, privacy, fairness and evidence", "mode": "network", "sources": "U C P O H E",
        "intro": "Benefits should be understandable, accessible and accountable. The proposed programme must protect people when they enquire, receive support, question a decision or report harm.",
        "nodes": [("CLEAR TERMS", "Published eligibility and coverage\nNo hidden participation conditions"),
                  ("SAFE PARTICIPATION", "Safeguarding before contact\nIndependent routes for concerns"),
                  ("DATA DIGNITY", "Minimum necessary information\nPurpose, access and correction"),
                  ("VISIBLE ACCOUNTABILITY", "Reasons, review and evidence\nReport poor outcomes honestly")],
        "caption": "These are programme requirements and proposed protections. Their inclusion in a graphic does not prove that local systems are operating.",
        "sections": [
            ("Free should not conceal a charge", "The Charter sets free membership and covered care and education at the point of delivery. Publish the actual scope and any excluded options clearly. The campaign must not imply that paying an intermediary, recruiting others or buying a product secures admission to the proposed benefit."),
            ("Safety is a delivery requirement", "Healthcare and education need appropriate professional and safeguarding arrangements before contact or enrolment. Reporting routes should not depend solely on the person being complained about. This collection does not invent a hotline or claim that a local protection team is staffed and reachable."),
            ("A report deserves a careful response", "Distinguish an allegation, an investigation and an established finding. Do not publish personal information or infer wrongdoing from a missing record. Safeguarding concerns require appropriate protection and qualified escalation; they should not be presented as ordinary customer-service statistics or publicity risks."),
            ("Measure without exposing people", "Publish evidenced access and outcome information, including limitations and poor results. Missing data is not zero, and few reports do not prove safety. Independent review should challenge unsupported claims without turning confidential beneficiary, clinical or learner records into public campaign material.")],
        "table": [("What a person should be able to ask", "What an accountable design supplies"),
                  ("Why was this decision made?", "A clear reason, the applicable rule and a route to request correction or review."),
                  ("Who can see my information?", "A purpose-specific explanation of access, sharing and retention."),
                  ("How do I raise a concern?", "An actually tested, accessible route before the service is described as live.")],
    },
    {
        "name": "09_who_is_responsible_for_delivery", "title": "A clear owner for every promise.",
        "theme": "Programme, local delivery and independent assurance", "mode": "layers", "sources": "U C O F H E",
        "intro": "The programme spans citizen benefits, local services and funding controls. Clear responsibilities help prevent an attractive proposal from being mistaken for a delivered or verified service.",
        "nodes": [("PROGRAMME DESIGN", "Define proposed scope and standards\nRecord adoption and unresolved decisions"),
                  ("LOCAL READINESS", "Verify authority, capacity and resources\nPublish place-specific terms"),
                  ("ACCOUNTABLE DELIVERY", "Fulfil the adopted service commitment\nKeep handovers and evidence traceable"),
                  ("INDEPENDENT ASSURANCE", "Review funding, access and outcomes\nRequire correction where evidence fails")],
        "caption": "Boxes describe responsibilities, not appointed officials, established legal powers or evidence of institutional endorsement.",
        "sections": [
            ("Design authority is not public authority", "Documents can propose standards and responsibilities without granting legal powers. The relevant operating party, local permissions and competent authority must be evidenced for the activity. A programme passport or governance chart must not be used to imply citizenship, regulatory status or territorial jurisdiction."),
            ("Local delivery needs accountable providers", "Healthcare requires properly authorised practitioners and accepted clinical responsibility. Education requires applicable teaching and recognition arrangements. Housing and infrastructure require lawful site and delivery conditions. A provider name on a draft list is not an executed agreement or confirmation of capacity."),
            ("Funding and approval need separation", "Finance prepares the affordability and restriction evidence for the adopted scope. Authorised people approve commitments under applicable controls, while independent reviewers examine the evidence. This infographic provides no payment instruction and changes no human, AI or automation authority."),
            ("Assurance should reach the public claim", "Before publication, test whether every claim is supported by the relevant record and period. A successful process check is not proof of improved livelihoods, health or learning. Where evidence is incomplete, qualify the claim and assign the unresolved decision rather than publishing a green status.")],
        "table": [("Responsibility", "Evidence before a claim of delivery"),
                  ("Programme and local adoption", "A versioned decision, competent approval and defined service scope."),
                  ("Provider and financial fulfilment", "Source records showing the exact service stage or receipt being reported."),
                  ("Independent review", "A reviewer disposition with findings, limitations and follow-up actions.")],
    },
    {
        "name": "10_from_proposal_to_local_launch", "title": "The path from idea to delivery.",
        "theme": "What must be ready before benefits begin", "mode": "flow", "dark": True, "sources": "U C I F O H E",
        "intro": "The offering is a proposed package, not a launch announcement. Progress should be described through evidence-based decisions, not an invented date or a promise that every country will participate.",
        "nodes": [("DEFINE", "Agree scope and local eligibility\nPublish what is and is not included"),
                  ("RESOURCE", "Verify the full commitment horizon\nSecure accountable delivery capacity"),
                  ("TEST", "Exercise access, safeguards and handovers\nReview independent evidence"),
                  ("AUTHORISE + REVIEW", "Release only the adopted local scope\nRe-test funding and service outcomes")],
        "caption": "This sequence is a proposed readiness model, not a dated rollout schedule, confirmation of approval or prediction of launch.",
        "sections": [
            ("Define the local offer precisely", "Set the geography, eligible cohort, proposed benefit level, local currency basis, covered care, learning provision and duration. Explain the passport's limited programme role. People should be able to distinguish the citizen package from investment participation, employment recruitment or a government travel document."),
            ("Resource the whole promise", "Demonstrate suitable funding for the stated commitment, including delivery, protection and continuity costs. Verify provider permissions, places and accountable staff. The proposed monthly US$500 headline is not sufficient evidence to enrol a cohort or advertise free services in a particular locality."),
            ("Test a real service journey", "Rehearse accessible enquiries, proportionate verification, referral acceptance, corrections, independent complaints and interruption handling. Use controlled evidence and protect personal information. Record failed tests and unresolved dependencies; a polished publication or successful website demonstration does not establish operational readiness."),
            ("Communicate the decision and keep reviewing", "Only an authorised local release should announce dates and application routes. Thereafter, review the funding basis each period, keep coverage changes clear and publish evidenced outcomes. Before then, citizen discussion should seek views without collecting unnecessary sensitive data or implying a reserved benefit.")],
        "table": [("Citizen-facing statement", "When it becomes appropriate"),
                  ("This is the proposal", "Now: describe the design and disclose unresolved terms without implying enrolment."),
                  ("Applications open here on this date", "Only after the actual local release and tested access route are evidenced."),
                  ("People received these benefits", "Only with source evidence for the stated cohort, period and service outcome.")],
    },
]


def base(board, number):
    scene = campaign.Scene(board["name"], 1600, 2200, board.get("dark", False), board["sources"])
    scene.header(f"{number:02d}", board["theme"])
    scene.text(70, 177, board["title"], 62, font=campaign.SERIF, width=1460)
    scene.text(70, 276, board["intro"], 28, width=1435)
    scene.text(70, 388, "HOW THE PARTS CONNECT", 17,
               "gold" if scene.dark else "copper", bold=True)
    return scene


def node(scene, left, top, width, title, body, fill="forest", height=145):
    scene.rect(left, top, width, height, fill)
    scene.text(left + 24, top + 22, title, 20, "white", bold=True, width=width - 48)
    scene.text(left + 24, top + 68, body, 23, "white", width=width - 48)


def diagram(scene, board):
    mode = board["mode"]
    nodes = board["nodes"]
    if mode == "network":
        positions = [(70, 455), (990, 455), (70, 725), (990, 725)]
        for left, top in positions:
            scene.line(800, 664, left + 270, top + 72, "gold" if scene.dark else "copper", 3)
        for index, ((title, body), (left, top)) in enumerate(zip(nodes, positions)):
            node(scene, left, top, 540, title, body, "forest" if index % 2 == 0 else "copper")
        scene.circle(655, 519, 290, "forest-deep" if not scene.dark else "white", "gold")
        scene.text(709, 590, "CITIZEN", 35, "white" if not scene.dark else "forest", font=campaign.SERIF, width=250)
        scene.text(706, 656, "DIGNITY / ACCESS", 18, "gold" if not scene.dark else "forest", width=240)
    elif mode == "flow":
        positions = [(70, 465), (865, 465), (865, 730), (70, 730)]
        campaign.arrow(scene, 710, 537, 837, 537, "gold" if scene.dark else "copper")
        campaign.arrow(scene, 1185, 632, 1185, 704, "gold" if scene.dark else "copper")
        campaign.arrow(scene, 837, 802, 737, 802, "gold" if scene.dark else "copper")
        for index, ((title, body), (left, top)) in enumerate(zip(nodes, positions)):
            node(scene, left, top, 640, title, body, "forest" if index % 2 == 0 else "copper")
    elif mode in {"layers", "lanes"}:
        for index, (title, body) in enumerate(nodes):
            top = 453 + index * 108
            scene.rect(70, top, 430, 91, "forest" if index % 2 == 0 else "copper")
            scene.text(95, top + 28, title, 21, "white", bold=True, width=380)
            scene.line(528, top + 45, 578, top + 45, "gold" if scene.dark else "copper", 3)
            scene.text(610, top + 12, body, 25, width=885)
            scene.line(610, top + 89, 1510, top + 89, "forest" if scene.dark else "line", 1)
    else:
        for index, (title, body) in enumerate(nodes):
            left, top = 70 + (index % 2) * 745, 455 + (index // 2) * 218
            node(scene, left, top, 710, title, body, "forest" if index % 2 == 0 else "copper", height=180)
    scene.text(70, 920, board["caption"], 23,
               "paper-deep" if scene.dark else "muted", width=1460)


def build_scene(board, number):
    scene = base(board, number)
    diagram(scene, board)
    for index, (title, body) in enumerate(board["sections"]):
        left = 70 + (index % 2) * 745
        top = 1030 + (index // 2) * 275
        scene.line(left, top, left + 705, top, "gold" if scene.dark else "copper", 3)
        heading_end = scene.text(left, top + 23, title, 30,
                                  "gold" if scene.dark else "forest", font=campaign.SERIF, width=695)
        end = scene.text(left, heading_end + 18, body, 24, width=695, leading=1.3)
        assert end < top + 265, (scene.name, title, end, top + 265)
    scene.text(70, 1610, "THE PRACTICAL DISTINCTIONS", 17,
               "gold" if scene.dark else "copper", bold=True)
    scene.rect(70, 1651, 1460, 52, "forest")
    scene.text(90, 1662, board["table"][0][0], 21, "white", bold=True, width=480)
    scene.text(620, 1662, board["table"][0][1], 21, "white", bold=True, width=880)
    for index, (question, answer) in enumerate(board["table"][1:]):
        top = 1720 + index * 77
        scene.text(90, top, question, 22, width=480, bold=True)
        scene.text(620, top, answer, 22, width=880)
        scene.line(70, top + 64, 1530, top + 64, "forest" if scene.dark else "line", 1)
    scene.text(70, 1970, "SOURCE BASIS / programme design, not independently verified operating results", 15,
               "gold" if scene.dark else "forest", bold=True)
    references = [f"{key}: {SOURCES[key]}" for key in board["sources"].split() if key != "U"]
    scene.text(70, 2002, " | ".join(references), 13, width=1460)
    scene.notes = "PROPOSED PROGRAMME. " + board["caption"] + " Source U: " + SOURCES["U"]
    scene.footer()
    return scene


def verify(scenes, pdf_path):
    assert len(scenes) == 10
    words = {}
    with pymupdf.open(pdf_path) as document:
        assert len(document) == 10
        for page, scene in zip(document, scenes):
            text = page.get_text()
            assert campaign.STATUS in text, scene.name
            spans = [span for block in page.get_text("dict")["blocks"] if "lines" in block
                     for line in block["lines"] for span in line["spans"] if span["text"].strip()]
            for index, span in enumerate(spans):
                bounds = pymupdf.Rect(span["bbox"])
                assert page.rect.contains(bounds), (scene.name, span["text"], "outside page")
                for other in spans[index + 1:]:
                    overlap = bounds & pymupdf.Rect(other["bbox"])
                    assert overlap.get_area() <= 1, (scene.name, span["text"], other["text"], "overlap")
            words[scene.name] = len(text.split())
            assert words[scene.name] >= 300, (scene.name, words[scene.name])
    return words


def build():
    campaign.brand.register_fonts()
    assert campaign.brand.SERIF == campaign.SERIF
    assert campaign.brand.SANS == campaign.SANS
    for key, source in SOURCES.items():
        if key != "U":
            assert (ROOT / source).is_file(), source
    scenes = [build_scene(board, number) for number, board in enumerate(BOARDS, 1)]
    OUT.mkdir(parents=True, exist_ok=True)
    combined = OUT / "AFRA_AID_programme_explained_10_infographics.pdf"
    campaign.render_pdf(scenes, combined)
    words = verify(scenes, combined)
    sheet = Image.new("RGB", (1500, 830), campaign.COLORS["paper-deep"])
    for index, scene in enumerate(scenes):
        campaign.render_pdf([scene], OUT / f"{scene.name}.pdf")
        campaign.render_svg(scene, OUT / f"{scene.name}.svg")
        with pymupdf.open(OUT / f"{scene.name}.pdf") as document:
            document[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False).save(OUT / f"{scene.name}.png")
            pixels = document[0].get_pixmap(matrix=pymupdf.Matrix(0.18125, 0.18125), alpha=False)
            sheet.paste(Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples),
                        ((index % 5) * 300, (index // 5) * 415))
        text = [scene.name, "=" * len(scene.name)]
        text.extend(element["text"] for element in scene.elements if element["kind"] == "text")
        text.extend(["", "DIAGRAM DESCRIPTION", scene.notes, "", "SOURCES"])
        text.extend(f"{key}: {SOURCES[key]}" for key in scene.source_keys.split())
        (OUT / f"{scene.name}.txt").write_text("\n".join(text), encoding="utf-8")
    sheet.save(OUT / "collection_preview.png")
    manifest = {
        "status": "PROPOSED PROGRAMME DESIGN - NOT AN ENROLMENT ANNOUNCEMENT",
        "eventType": "afra.programme_infographics.generated", "causationId": "owner-request-ten-rich-programme-infographics",
        "correlationId": str(campaign.uuid4()), "timestampUtc": campaign.datetime.now(campaign.timezone.utc).isoformat(),
        "poster_count": 10, "word_counts": words,
        "annual_illustration": {"formula": "500 * 12", "usd": 500 * 12, "meaning": "Illustration, not a funded commitment"},
        "sources": {key: {"reference": source, "sha256": hashlib.sha256((ROOT / source).read_bytes()).hexdigest() if key != "U" else None}
                    for key, source in SOURCES.items()},
        "checks": ["10 pages", "at least 300 words per page including sources", "no overlapping text spans", "no out-of-page text", "proposal label on every page"],
        "files": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(OUT.iterdir()) if path.suffix in {".pdf", ".png", ".svg", ".txt"}},
    }
    (OUT / "source_and_validation_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    archive = OUT.parent / "AFRA_AID_10_rich_programme_infographics.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
        for path in sorted(OUT.iterdir()):
            if path.is_file():
                bundle.write(path, path.name)
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
    print(json.dumps({"posters": 10, "words": words, "output": str(OUT), "archive": str(archive)}))


if __name__ == "__main__":
    build()