# GaugeLink compliance readiness — Canada, US, EU and UK

Engineering screening dated **2026-10-07**. Status: **ASSESSMENT REQUIRED**.
No certification, conformity declaration, approved marking, test-level compliance
or physical qualification is established. This document prepares a reviewable
product and test program; it is not a legal opinion or a certificate.

The product is now [one GaugeLink with four observational profiles](UNIFIED_LINK.md).
The metrology profile has a narrow software implementation. Field, machine and
thermal profiles are planned. The shared Link runtime and NCP remain authoritative;
the readiness report has no measurement or runtime authority.

[CSA Group](https://www.csagroup.org/) is a standards/testing/certification
organization, not one universal compliance requirement.
[CSE's automation page](https://cse-global.com/automation/) describes integration
services and use cases, not a normative standard. Its scope includes functions
well beyond GaugeLink's observational role. Neither page confers approval.

The subsequent [reference design and test preparation](REFERENCE_DESIGN_AND_TEST_PLAN.md)
provides candidate components, contact-level interconnect, an executable ideal-wire
fault model and a physical-test worksheet. These candidates do not resolve the
unknown installed inventory below. [Its verification record](SAFETY_EMC_INCREMENT.md)
keeps synthetic results separate from physical qualification.

## Supplied boundary and applicability decision

**Known:** offline Python software, existing Link/Station receive-only path,
synthetic fixtures and software fault-injection evidence. The selected force
format is Mark-10 Series 5 numeric-plus-N/CRLF, real-time, normal polarity,
9600/8N1. Duration is >0..3600 s, bytes 1..8192, chunks 1..128, CRLF records 1..32,
optional idle timeout >0..3600 s. Defaults: 10 s, 8192 bytes, 64 chunks, 32 records,
no idle timeout. These are software acquisition limits, not electrical ratings.

**Proposed first physical variant:** supervised ordinary-location bench use;
externally supplied low-voltage power; documented isolated instrument interface;
local evidence storage. A candidate 5 V SBC assembly is described in
[the developer-kit note](LINK_SBC_DEVELOPER_KIT.md). None of its hardware is attested.

**Unknown:** actual model/capacity/serial/firmware, board, adapter, isolation rating,
cable/pinout, supply, enclosure, radio/antenna, battery, environmental limits,
installation and legal manufacturer/importer/representative. Markets are Canada,
US, EU, Great Britain and Northern Ireland; individual provinces, states, member
states and customers remain unselected. No market placement or sales history is
established by this repository. No exemption is assumed from prototype status.

For each supplied variant, resolve these steps in order:

1. Software-only distribution, component, development kit, finished apparatus,
   supplied power supply, or installed system? Record seller/manufacturer and
   destination obligations for that boundary.
2. Exact voltage/energy, ports, radio/antenna, battery and optical emissions?
   Software `radio: NOT_USED` does not attest that a board has no radio.
3. Intended environment and reliance: supervised observation versus machine
   control, protective alarm, hazardous location or sector-regulated decision?
4. Select applicable laws and assessment routes; have the assessor select the
   national standard editions, particulars and test conditions for that variant.
5. Close evidence gaps and obtain authorized release review before markings or
   compliance claims. A supplier-certified component does not certify the assembly.

## Market map

These are conditional obligations, not completed assessments. **High confidence**
means the cited public source supports the scope/date; **conditional** means
GaugeLink's actual configuration or market role is still unresolved.

| Market / authority | Binding regime or official guidance | Conditional GaugeLink action |
| --- | --- | --- |
| Canada / provincial-territorial electrical authority | [Ontario O.Reg.438/07](https://www.ontario.ca/laws/regulation/070438), binding example; [ESA marks guidance](https://esasafe.com/electrical-products/recognized-certification-marks/) | Confirm destination AHJ, product scope and approval/field-evaluation route; Ontario does not establish other provinces' requirements. |
| Canada / ISED | [ICES-003 Issue 7](https://ised-isde.canada.ca/site/spectrum-management-telecommunications/en/devices-and-equipment/interference-causing-equipment-standards-ices/ices-003-information-technology-equipment-including-digital-apparatus), regulatory standard, plus ICES-Gen | Likely digital-apparatus candidate. Evaluate [ICES-001](https://ised-isde.canada.ca/site/spectrum-management-telecommunications/en/devices-and-equipment/radio-equipment-standards/category-ii-equipment-standards-list/ices-001-industrial-scientific-and-medical-ism-equipment) only where its ISM/RF-energy scope actually applies; the word industrial alone is insufficient. |
| Canada / ISED radio | [RSS-Gen](https://ised-isde.canada.ca/site/spectrum-management-telecommunications/en/devices-and-equipment/radio-equipment-standards/radio-standards-specifications-rss/rss-gen-general-requirements-compliance-radio-apparatus), regulatory standard; current Issue 6 with transition | Determine technology-specific RSS and RF exposure requirements, host/module/antenna conditions and certification. GNSS receiver and transmitter roles require classification, not an assumption that all radios follow the same route. |
| US / OSHA and installation AHJ | [29 CFR1910.303](https://www.osha.gov/laws-regs/regulations/standardnumber/1910/1910.303), binding workplace rule; [NRTL FAQ](https://www.osha.gov/nationally-recognized-testing-laboratory-program/frequently-asked-questions), guidance | Determine required approval and suitable installation, including certification scope where relevant. State/local electrical-code adoption remains open. |
| US / FCC | [47 CFR15.101](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-B/section-15.101), regulatory text | Determine class, emissions, authorization/SDoC and labeling for the final digital device. Radio integration/RF exposure require a separate assessment if fitted. No exemption claimed. |
| EU / national market-surveillance authorities | [EMC2014/30/EU](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32014L0030), binding directive implemented nationally | Assess emissions/immunity, technical file, instructions, declaration and CE route. Radio equipment classification can change the applicable framework. |
| EU / electrical and radio regimes | [LVD2014/35/EU](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32014L0035), [RED2014/53/EU](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32014L0053), binding directives | LVD voltage range is 50–1000 VAC / 75–1500 VDC. A 5 V-only bridge may be outside LVD; supplied mains equipment still needs review. RED safety has no voltage floor. Current [RED cybersecurity guidance](https://single-market-economy.ec.europa.eu/sectors/electrical-and-electronic-engineering-industries-eei/radio-equipment-directive-red_en) identifies requirements applying since August 2025; assess applicability if connected radio is supplied. |
| EU / environmental authorities | [RoHS guidance](https://environment.ec.europa.eu/topics/waste-and-recycling/rohs-directive_en) on Directive2011/65/EU; [WEEE producer guidance](https://europa.eu/youreurope/business/product-rules-compliance/recycling-waste-management/weee-responsibilities/index_en.htm) on Directive2012/19/EU | Classify EEE, retain materials evidence/current exemptions and resolve national registration, marking and end-of-life duties. These guidance pages are not the statutes. |
| EU / cybersecurity authorities | Regulation(EU)2024/2847; [Commission summary](https://digital-strategy.ec.europa.eu/en/policies/cra-summary) and [reporting guidance](https://digital-strategy.ec.europa.eu/en/policies/cra-reporting) | Determine CRA scope for commercial hardware/software with direct or indirect connections. Article14 reporting applies from **2026-09-11**; main obligations from **2027-12-11**. Establish vulnerability/incident triage and accountable people if in scope now. Private source code alone does not prove market placement or an exemption. |
| Great Britain / OPSS and other enforcement bodies | [GB product guidance](https://www.gov.uk/guidance/placing-manufactured-goods-on-the-market-in-great-britain), [EMC guidance](https://www.gov.uk/government/publications/electromagnetic-compatibility-regulations-2016/electromagnetic-compatibility-regulations-2016-great-britain), [radio guidance](https://www.gov.uk/government/publications/radio-equipment-regulations-2017/radio-equipment-regulations-2017-great-britain) | Assess EMC2016, electrical safety2016, radio2017 and RoHS2012 as applicable. Current policy accepts CE alongside UKCA for listed regimes; conformity still must be demonstrated. [WEEE responsibilities](https://www.gov.uk/guidance/electrical-and-electronic-equipment-eee-producer-responsibility) are additional. |
| Northern Ireland | [NI product guidance, updated2026-04-08](https://www.gov.uk/guidance/placing-manufactured-goods-on-the-market-in-northern-ireland) under the Windsor Framework | Determine applicable EU sector rules and UK duties. CE, or CE+UKNI for relevant UK-body assessment; UKCA alone is not the NI route. Do not infer that every EU rule, including CRA, automatically applies to NI; confirm that separately. |

## Candidate test standards and dates

Standards are assessment candidates unless a law, adopted code or customer
contract makes a particular requirement binding. This task read public catalog
metadata and official notices, not licensed normative clauses. No clause mapping
or normative test limits are invented.

| Candidate | Public source and verified status | Selection still required |
| --- | --- | --- |
| IEC61010-1:2010 with AMD1:2016 | [IEC catalog](https://webstore.iec.ch/en/publication/4279); measurement/control/laboratory safety family | Final equipment class, national adoption, particular parts, national differences, insulation/energy category and test plan |
| CSA C22.2 No.61010-1-12 / UL61010-1 edition3, Update4 | [CSA notice38, 2025-02-26](https://www.csagroup.org/wp-content/uploads/MeasurementControlandLaboratoryEquipment38.pdf): new certifications and major updates received from **2026-05-15** evaluated to the announced update | Confirm current program and exact supplied configuration with assessor; this date is a CSA program notice, not a universal statutory commencement |
| IEC61010-2-201:2024 | [IEC catalog](https://webstore.iec.ch/en/publication/64909), edition3 | Only if control-equipment classification applies; an observational profile does not itself settle product classification |
| IEC61326-1:2020 | [IEC catalog](https://webstore.iec.ch/en/publication/62793), edition3 | Environments, ports, particulars, performance criteria; exact EU harmonised/GB designated references and restrictions need verification at release |
| IEC62443-4-1:2018 and relevant component/system parts | [IEC catalog](https://webstore.iec.ch/en/publication/33615); [NIST SP800-82r3](https://www.nist.gov/publications/guide-operational-technology-ot-security) is separate nonbinding OT guidance | Supplier development lifecycle versus integrator/asset-owner duties; threat model and scope first. No security level or certification claimed |
| IEC60825-1:2014 | [IEC catalog](https://webstore.iec.ch/en/publication/3587), edition3; [FDA laser requirements](https://www.fda.gov/radiation-emitting-products/home-business-and-entertainment-products/laser-products-and-instruments) are a separate US screen | Only if a field variant incorporates/modifies laser equipment; importing a readout is a different supplied boundary |
| IEC61508 / sector-specific functional safety | [IEC61508-1 catalog](https://webstore.iec.ch/en/publication/5515) | Safety functions are excluded now. A future request needs an independently authorized safety lifecycle and system assessment; no SIL/PL claim |

## CSE use-case disposition

This is GaugeLink's engineering disposition of the categories on
[CSE's page](https://cse-global.com/automation/), not an assertion about CSE's
requirements or an exhaustive sector certification matrix.

| Application | GaugeLink role and boundary |
| --- | --- |
| Plant information, quality and process observation | Candidate evidence input after profile, interface and site qualification; industrial network/security responsibilities must be allocated |
| SCADA, PLC/DCS, drives and legacy machine integration | Machine profile planned; observations only. No write/control path, remote configuration or guaranteed synchronization |
| Emergency/process shutdown, integrated safety control, fire/gas | Excluded protective function. Diagnostic evidence must never become the protection path or replace independent safety functions |
| Wellhead hydraulic/pneumatic systems and process skids | Planned observations only outside hazardous/control boundaries; assess pressure/process and electrical interfaces at system level |
| Subsea systems | No underwater, pressure, corrosion, marine or remotely operated qualification. Requires a separately defined deployment variant |
| Intelligent transportation, tolling and tunnel systems | Planned asset/field evidence only; no traffic control, protective tunnel ventilation or custody/financial decision authority |
| Furnaces and fluid-bed incineration | Planned thermal/process evidence only; no burner/heater control, combustion protection or shutdown role |

Hazardous-location apparatus and associated circuits need their own scope review
under applicable national rules and, in the EU, [ATEX2014/34/EU](https://eur-lex.europa.eu/eli/dir/2014/34/oj).
Machinery integration requires system-level assessment; the EU
[Machinery Regulation2023/1230](https://eur-lex.europa.eu/eli/reg/2023/1230/en)
generally applies from **2027-01-20**. Neither scope is waived by a receive-only
software interface. Medical, nuclear, revenue/legal metrology and consumer uses
are outside the present intended-use definition and need a new applicability review.

## Engineering requirements, risks and acceptance evidence

These are proposed GaugeLink design/release requirements, not quotations of
normative standards. Responsible roles must be assigned named people before
distribution. All physical acceptance results are **NOT PERFORMED**.

| ID / risk | Required control and verification | Owner / present evidence |
| --- | --- | --- |
| GL-E01 shock, energy and misconnections | Freeze schematic/BOM, power source, polarity/protection, every connector/pinout, isolation/grounding and fault behavior. Never connect RS-232 voltage directly to SBC GPIO. Assessor sets applicable ratings and single-fault tests. | Hardware/lab; configuration and test evidence absent |
| GL-E02 unintended influence on instrument/machine | Review TX and modem-control pins, startup/USB enumeration, reset, unplug and fault states; evaluate loading and isolation with schematics and physical captures. Software open/read tests alone cannot show electrical non-interference. | Hardware/shared Link; software no-write seam evidence only |
| GL-E03 emissions/immunity leading to corrupted or stale evidence | Lab specifies representative modes/ports/cables, levels and criteria. During authorized testing compare known input to retained output and diagnostic status. Disturbance must not create valid-looking fabricated output; every anomaly stays visible. | Lab/GaugeLink; no EMC tests; syntactically valid corruption remains undetectable without stronger source evidence |
| GL-E04 thermal/mechanical/ingress hazards | Review mounting, strain relief, accessible surfaces, ventilation, flammability, handling and foreseeable environment. Set measured operating limits; qualify final enclosure. | Hardware/lab; CAD is not IP/NEMA/impact/flammability evidence |
| GL-D01 lost/truncated/misidentified readings | Bound duration/bytes/chunks/records, preserve malformed/incomplete bytes, reject wrong profile/units, bind configuration, keep separate identical readings. Verify disconnect, cancellation, idle timeout and raw restoration. | GaugeLink/shared Link; existing acquisition and Station regression suites; source completeness remains unknown |
| GL-D02 false time/metrology authority | Preserve host/source clocks and unknown synchronization; retain calibration declarations without authenticity claims. NCP owns corrections/uncertainty/decision rules; quality stays held. | NCP/metrology owner; synthetic golden comparisons and refusal evidence, no actual calibration |
| GL-S01 hostile file/device input | Strict bounded parsers; no shell/device commands from payload; no arbitrary drivers or implicit downloads. Extend malformed and resource-bound cases for each future adapter. | GaugeLink; existing parser/transport tests, no universal protocol claim |
| GL-S02 replacement of local evidence or software | Apply least-privilege host accounts, port/file permissions, protected storage/backups and controlled installation. Define trusted update/signing and rollback policy before remote deployment. Local hashes alone do not authenticate anything. | Deployment/security owner; no signed-update service or multi-user access control provided |
| GL-S03 dependency vulnerability or unsupported release | Maintain exact software/dependency inventory, vulnerability intake and reporting triage, supported versions, support-period declaration and corrective release process. Preserve findings and changes; assign CRA responsibility where applicable. | Product security/manufacturer; wheel hashes/test receipts exist; operational support process and vulnerability assessment remain open |
| GL-P01 misleading product claims | Distinguish implemented/planned profiles and software/physical evidence in UI/docs. Every readiness result keeps release=false and certification unestablished; failed/unknown checks cannot be cleared by selecting a market/profile. | GaugeLink; executable report and regression tests; report is not an installation interlock |

## Qualification sequence and technical-file contents

1. Product owner freezes the supplied boundary, variants, roles and intended use;
   document every missing inventory item. Compliance lead approves the scope map.
2. Hardware engineer creates schematics, critical-component inventory, wiring,
   power/ground/isolation analysis and hazard register. Obtain supplier reports
   with their conditions of acceptability; retain gaps rather than inferring values.
3. Laboratory selects standards, national differences, test levels and performance
   criteria. No physical tests are authorized by this software task.
4. On a separately authorized bench, establish actual device/settings and compare
   recordings against a suitable reference method. Retain raw data, instrument
   identity/calibration, environment, procedure, operator, expected/actual behavior
   and uncertainty through existing NCP mechanisms.
5. Execute selected safety/EMC/radio/environmental tests on the final configuration;
   repeat affected tests after component/cable/software/enclosure changes.
6. Review reproducible software build, dependency/SBOM inventory, supported OS/ARM
   tests, vulnerability results, update/support policy, production checks and
   supplier change control. Windows OS-seam tests do not qualify Linux hardware.
7. Complete risk closure, labels/instructions/translations, market-specific
   declarations/registrations/approval evidence and accountable release review.
   Archive the exact technical file and its revision/retention policy.

## Offline report and unsent CSA intake

```sh
gaugelink readiness
gaugelink readiness --market ca --profile metrology --output readiness-ca.json
gaugelink readiness --market eu --profile machine
gaugelink readiness --market gb --profile thermal --use safety
```

Markets: `all`, `ca`, `us`, `eu`, `gb`, `ni`. Profiles: `metrology`, `field`,
`machine`, `thermal`. Uses: `observation`, `control`, `safety`, `hazardous_location`.
All current results exit **2** because release is unestablished. This includes a
successfully produced report. Planned profiles report `PROFILE_NOT_IMPLEMENTED`;
excluded uses report `UNSUPPORTED_USE`. Exports reuse atomic no-clobber publication.
The command opens no port, does no discovery, needs no NET installation and sends
nothing. It cannot accept self-certifying evidence or authorize capture/release.

The technical intake is **prepared but not sent**: GaugeLink, four profiles,
first metrology software subset, supervised low-voltage ordinary-location
candidate; requested markets as above; current reference boundary and unknown
inventory; candidate safety/EMC/security families; retained software test/build
receipts; hazard register and physical test gaps. Ask the assessor to determine
supplied-product classification, applicable national editions/particulars,
approval routes and representative variant/test configuration. No certification
mark, contract number or physical test result is supplied or invented.

## Verification log and open legal scope

Official sources above were searched/read on 2026-10-07. IEC/UL public catalog
scopes and the CSA program notice support candidate selection only. Restricted
standard texts were not used to derive clauses. ISA search results exposed an AI
use restriction; no ISA standard/whitepaper was retrieved for clause analysis;
the security candidate uses IEC's public catalog and NIST guidance.

Some direct EUR-Lex ELI URLs returned an anti-bot page. Indexed official legal
text, public EUR-Lex summaries and Commission pages supported the stated scopes
and dates. Full current consolidated texts/amendments, exact harmonised/designated
lists and all national implementation details were **not fully verified**.
RSS-Gen Issue6 was verified on the current ISED page; its transition must be
checked against the actual radio submission date. No invented grandfathering.

Before release, complete province/state/member-state and sector mapping; confirm
CRA class, scope and transition, NI treatment and current RED/CRA interaction;
assess privacy/location/image data, legal metrology, consumer safety, chemicals,
batteries, packaging and environmental obligations if the actual variant triggers
them. These are unresolved screens, not findings of exemption or compliance.
