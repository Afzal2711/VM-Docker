"""Authoring source for the Arthveda Securities Ltd policy handbook and control register.

The documents are rendered from COMPANY, and build_graph() states the graph that a reader
should be able to derive from those documents.
"""

import re

COMPANY = {
    "document_control": {
        "reference": "AS/HB/2026-01",
        "version": "1.0",
        "date_of_issue": "2026-11-27",
        "approved_by": "Board of Directors",
        "classification": "Internal",
        "control_register_reference": "AS/CR/2026-01",
    },
    "corporate": {
        "name": "Arthveda Securities Ltd",
        "cin": "U67120MH2011PLC219876",
        "registrations": [
            {"type": "Stockbroker", "number": "INZ000312845"},
            {"type": "Depository Participant", "number": "IN-DP-612-2021"},
        ],
        "registered_office": "Lower Parel, Mumbai, Maharashtra",
        "hosting": "AWS Mumbai region (ap-south-1)",
        "business": (
            "Retail broking and depository services for resident and non-resident Indian clients, "
            "delivered through the Arthveda mobile and web applications."
        ),
    },
    "owners": [
        {"employee_id": "AS10427", "name": "Ananya Rao", "role": "Chief Compliance Officer", "department": "Compliance", "email": "ananya.rao@arthveda.in"},
        {"employee_id": "AS10518", "name": "Vikram Sethi", "role": "Principal Officer (PMLA)", "department": "Compliance", "email": "vikram.sethi@arthveda.in"},
        {"employee_id": "AS10233", "name": "Rahul Mehta", "role": "Chief Information Security Officer", "department": "Information Security", "email": "rahul.mehta@arthveda.in"},
        {"employee_id": "AS10691", "name": "Priya Nair", "role": "Head of KYC Operations", "department": "Operations", "email": "priya.nair@arthveda.in"},
        {"employee_id": "AS10384", "name": "Suresh Iyer", "role": "Head of IT Infrastructure", "department": "Information Technology", "email": "suresh.iyer@arthveda.in"},
        {"employee_id": "AS10755", "name": "Meera Kulkarni", "role": "Data Protection Officer", "department": "Legal and Compliance", "email": "meera.kulkarni@arthveda.in"},
        {"employee_id": "AS10812", "name": "Arjun Desai", "role": "Head of Vendor Management", "department": "Procurement", "email": "arjun.desai@arthveda.in"},
    ],
    "applications": [
        {"asset_id": "SYS-ONB", "name": "Onboarding App", "category": "Customer Application", "criticality": "High", "stores_pii": True, "hosting": "AWS Mumbai", "owner_role": "Head of KYC Operations", "depends_on": ["SYS-VIPV", "SYS-KRA", "SYS-CKYC", "SYS-DMS", "SYS-NOTIFY"], "description": "Mobile and web application used by clients to submit KYC information, upload documents and sign the account opening form electronically."},
        {"asset_id": "SYS-VIPV", "name": "VIPV Platform", "category": "Vendor SaaS", "criticality": "High", "stores_pii": True, "hosting": "Vendor cloud (India)", "owner_role": "Head of KYC Operations", "depends_on": ["SYS-DMS"], "description": "Third-party platform for Video In-Person Verification, providing liveness detection, geo-tagging and session recording."},
        {"asset_id": "SYS-KRA", "name": "KRA Gateway", "category": "Integration", "criticality": "High", "stores_pii": True, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": ["SYS-BO"], "description": "Integration service that uploads KYC records to the KYC Registration Agency and retrieves existing client records."},
        {"asset_id": "SYS-CKYC", "name": "CKYCRR Connector", "category": "Integration", "criticality": "Medium", "stores_pii": True, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": ["SYS-BO"], "description": "Integration service that searches and downloads client records from the Central KYC Records Registry."},
        {"asset_id": "SYS-BO", "name": "Back-office Client Master", "category": "Core Application", "criticality": "Critical", "stores_pii": True, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": ["SYS-NTP"], "description": "System of record for client accounts, KYC status, account closures and client master data."},
        {"asset_id": "SYS-OMS", "name": "Trading OMS", "category": "Core Application", "criticality": "Critical", "stores_pii": False, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": ["SYS-BO", "SYS-NTP"], "description": "Order management system that routes client orders to the exchanges and enforces trading access."},
        {"asset_id": "SYS-SIEM", "name": "SIEM", "category": "Security Tooling", "criticality": "High", "stores_pii": False, "hosting": "AWS Mumbai", "owner_role": "Chief Information Security Officer", "depends_on": ["SYS-NTP"], "description": "Security information and event management platform that collects, correlates and stores logs from ICT systems."},
        {"asset_id": "SYS-NTP", "name": "NTP Servers", "category": "Infrastructure", "criticality": "Medium", "stores_pii": False, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": [], "description": "Internal Network Time Protocol servers that provide the reference clock for ICT systems."},
        {"asset_id": "SYS-DMS", "name": "Document Management System", "category": "Core Application", "criticality": "High", "stores_pii": True, "hosting": "AWS Mumbai", "owner_role": "Head of IT Infrastructure", "depends_on": [], "description": "Repository for KYC documents, account opening forms and VIPV recordings, with retention and purge rules."},
        {"asset_id": "SYS-NOTIFY", "name": "SMS and Email Gateway", "category": "Vendor SaaS", "criticality": "Medium", "stores_pii": True, "hosting": "Vendor cloud (India)", "owner_role": "Head of Vendor Management", "depends_on": [], "description": "Third-party service that sends one-time passwords, account alerts and client communications."},
    ],
    "chapters": [
        {
            "name": "KYC and Client Onboarding",
            "introduction": "This chapter contains the policies that govern how Arthveda identifies, verifies and onboards its clients, and how client accounts are maintained and closed.",
            "policies": [
                {
                    "reference": "AS/KYC/01", "title": "Client Onboarding and KYC Policy", "version": "3.1",
                    "effective_date": "2026-04-01", "review_frequency": "Annual",
                    "owner_role": "Head of KYC Operations", "approved_by": "Board of Directors",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy sets out how Arthveda Securities Ltd identifies, verifies and onboards clients for broking and depository services, in line with the SEBI KYC Master Circular dated October 12, 2023 and the Prevention of Money Laundering Act, 2002. It applies to all individual and non-individual clients, all onboarding channels, and all employees and vendors involved in client onboarding. The Principal Officer is responsible for anti-money laundering oversight of the onboarding process."),
                        ("2", "Digital Onboarding", "Clients may open an account digitally through the Onboarding App. Digital onboarding consists of electronic collection of KYC information, online verification of documents, Video In-Person Verification and electronic signature of the account opening form."),
                        ("2.1", "Eligibility for Digital Onboarding", "Digital onboarding is available only to clients who are physically located in India at the time of onboarding. The Onboarding App shall confirm through IP geolocation that the client device is in India, and sessions originating outside India shall be terminated before they reach the VIPV Platform. Non-resident Indian clients, Overseas Citizen of India cardholders and foreign nationals residing outside India shall not be onboarded digitally. Such clients shall submit physical KYC documents attested by an authorised signatory and complete in-person verification at an Arthveda branch. Video In-Person Verification requirements are set out in Section 2.3 of this policy."),
                        ("2.2", "Collection of KYC Information", "KYC information shall be collected from the client in the CKYCRR template prescribed for individuals, through the Onboarding App. The PAN of the client shall be verified with the Income Tax database, and the client shall not be asked to upload a copy of the PAN card. Where a Central KYC Identifier is available, the existing record shall be retrieved through the CKYCRR Connector and the identifier recorded in the Back-office Client Master. Proof of identity and proof of address shall be collected as an officially valid document, or fetched as an equivalent e-document through DigiLocker. Income range, occupation, FATCA and CRS declarations and Politically Exposed Person status shall be captured in Part II of the account opening form."),
                        ("2.3", "Video In-Person Verification", "Where physical in-person verification is not carried out, Arthveda shall complete Video In-Person Verification through the VIPV Platform. The consent of the client shall be recorded in an auditable and alteration-proof manner. The VIPV Platform shall initiate random actions to confirm that the session is live, perform face liveness and spoof detection, and record the session with live GPS coordinates and a date and time stamp using tamper-proof technology. Connections through VPNs, proxy servers or spoofed IP addresses shall be blocked. An authorised official of Arthveda shall be present during every session, and sessions shall be subject to concurrent audit. Encryption of data between the client device and the platform shall follow Section 3.2 of the Information Security Policy (AS/ISP/01)."),
                        ("2.4", "Verification of Mobile Number and Email", "The mobile number and email address of every client shall be verified through a one-time password sent by the SMS and Email Gateway before the account is activated in the Onboarding App. OTP verification is mandatory for all clients, including clients whose mobile number is already tagged as verified and Aadhaar-seeded in the KRA system. All client communications shall be sent only to the verified mobile number and email address."),
                        ("3", "KRA and CKYCRR Reporting", "Arthveda reports the KYC records of its clients to a KYC Registration Agency through the KRA Gateway, and to the Central KYC Records Registry through the CKYCRR Connector."),
                        ("3.1", "Upload of KYC Records to the KRA", "After completing the KYC process for a new client, KYC Operations shall upload the KYC record through the KRA Gateway within three working days from the date of completion of the KYC process. The upload shall include Part I of the account opening form in the CKYCRR template and the Part II information described in Section 2.2 of this policy: income range, FATCA and CRS details, Politically Exposed Person status, occupation and the Central KYC Identifier, where available. Any modification to client KYC details shall be uploaded within the same timeline, and the upload status shall be tracked in the Back-office Client Master."),
                        ("3.2", "Use of Records Fetched from the KRA", "When a KYC record is fetched through the KRA Gateway, KYC Operations shall review the attribute-wise validation tags shared by the KRA. For attributes that are not tagged as validated, additional information or documents shall be obtained from the client before the account is activated. Arthveda retains ultimate responsibility for the KYC of its clients, including enhanced due diligence appropriate to the risk profile of each client."),
                        ("4", "Record Keeping", "KYC records, account opening forms, VIPV recordings and supporting documents shall be stored in the Document Management System. They shall be retained for the periods set out in Section 3.1 of the Data Privacy and Retention Policy (AS/DP/01)."),
                    ],
                },
                {
                    "reference": "AS/ACC/01", "title": "Account Maintenance and Closure Policy", "version": "2.0",
                    "effective_date": "2026-04-01", "review_frequency": "Annual",
                    "owner_role": "Head of KYC Operations", "approved_by": "Risk Management Committee",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy governs the maintenance, modification and closure of client trading and demat accounts held with Arthveda Securities Ltd. It applies to all client accounts and to the KYC Operations, Back-office and Customer Service teams."),
                        ("2", "Account Closure", "A client may request account closure through the Onboarding App or by a signed written request. Customer Service shall confirm that there are no open positions, pending obligations or balances, transfer any remaining securities as instructed by the client, and settle the funds balance within five working days of the request. Back-office shall then mark the account as closed in the Back-office Client Master and disable trading access in the Trading OMS. A closure confirmation shall be sent to the email address verified under Section 2.4 of the Client Onboarding and KYC Policy (AS/KYC/01)."),
                        ("3", "Dormant and Incomplete Accounts", "Accounts with no trades for twenty-four months shall be flagged as inactive in the Back-office Client Master, and the client shall be asked to reconfirm their KYC details before trading resumes. Applications where the KYC record of the client was fetched from the KRA but the account was not opened shall be marked incomplete and archived in the Document Management System after ninety days."),
                        ("4", "Change of Client Details", "Requests to change the name, address, mobile number or email of a client shall be supported by the documents specified in the Client Onboarding and KYC Policy, verified against the original documents, and updated in the Back-office Client Master. Updated details shall be reported to the KRA as described in Section 3.1 of the Client Onboarding and KYC Policy (AS/KYC/01)."),
                    ],
                },
            ],
        },
        {
            "name": "Information Security",
            "introduction": "This chapter contains the policies that protect the confidentiality, integrity and availability of Arthveda information, ICT systems and outsourced services.",
            "policies": [
                {
                    "reference": "AS/ISP/01", "title": "Information Security Policy", "version": "4.0",
                    "effective_date": "2026-01-15", "review_frequency": "Annual",
                    "owner_role": "Chief Information Security Officer", "approved_by": "Board of Directors",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy defines the information security requirements that protect Arthveda information and ICT systems. It applies to all employees, contractors, vendors and ICT systems, whether hosted on premises, in the AWS Mumbai region or by a vendor."),
                        ("2", "Access Control", "Access to ICT systems shall be granted on a least-privilege, role basis and approved by the application owner. Multi-factor authentication is mandatory for remote access, privileged accounts and all access to the Back-office Client Master and the Trading OMS. User access shall be reviewed every quarter, and access for leavers shall be removed within one working day."),
                        ("3", "Cryptography", "Client data and other confidential information shall be protected with strong encryption, using keys managed in the AWS Key Management Service. Encryption keys shall be rotated at least once a year."),
                        ("3.1", "Data at Rest", "Databases, file stores and backups that hold client data shall be encrypted with AES-256. This applies to the Back-office Client Master, the Document Management System and all backups of these systems."),
                        ("3.2", "Data in Transit", "All data in transit shall be encrypted using TLS 1.2 or higher. Data exchanged between the client device and the Onboarding App or the VIPV Platform shall be encrypted end to end, up to the hosting point of the application."),
                        ("4", "CERT-In Point of Contact", "The Chief Information Security Officer is designated as the Point of Contact of Arthveda for CERT-In. The Point of Contact details shall be submitted to CERT-In in the format specified by CERT-In and updated within seven days of any change. All communications and directions from CERT-In shall be routed to the Point of Contact, who shall coordinate the response in accordance with Section 3 of the Cyber Incident Response Policy (AS/IRP/01)."),
                        ("5", "Cyber Security and Cyber Resilience Framework", "Arthveda ICT systems, including the Onboarding App and the VIPV Platform used for client onboarding and KYC, shall comply with the SEBI Cyber Security and Cyber Resilience Framework. Compliance shall be assessed every year by an independent auditor, and the findings shall be reported to the Technology Committee of the Board."),
                    ],
                },
                {
                    "reference": "AS/TPR/01", "title": "Outsourcing and Vendor Risk Policy", "version": "1.2",
                    "effective_date": "2026-02-01", "review_frequency": "Annual",
                    "owner_role": "Head of Vendor Management", "approved_by": "Risk Management Committee",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy governs the selection, onboarding and oversight of vendors that provide services or ICT systems to Arthveda, including outsourced activities that involve client data. It applies to all vendor relationships approved by the Vendor Management team."),
                        ("2", "Vendor Due Diligence", "Before a vendor is engaged, Vendor Management shall complete a risk assessment covering the financial standing, information security controls, data localisation and regulatory compliance of the vendor. Vendors that process client data, such as the providers of the VIPV Platform and the SMS and Email Gateway, shall store that data in India, complete a security questionnaire, agree to audit rights in the contract, and meet the requirements of Section 5 of the Information Security Policy (AS/ISP/01)."),
                        ("3", "Ongoing Monitoring", "Critical vendors, including the providers of the VIPV Platform and the SMS and Email Gateway, shall be reviewed every year against their contracted service levels and security obligations. Security incidents reported by a vendor shall be handled under Section 3 of the Cyber Incident Response Policy (AS/IRP/01)."),
                    ],
                },
            ],
        },
        {
            "name": "Incident Management",
            "introduction": "This chapter sets out how Arthveda detects, responds to and reports cyber security incidents.",
            "policies": [
                {
                    "reference": "AS/IRP/01", "title": "Cyber Incident Response Policy", "version": "2.3",
                    "effective_date": "2025-07-01", "review_frequency": "Annual",
                    "owner_role": "Chief Information Security Officer", "approved_by": "Board of Directors",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy sets out how Arthveda detects, responds to, reports and learns from cyber security incidents affecting its ICT systems, data or vendors. It applies to all employees, vendors and ICT systems."),
                        ("2", "Incident Classification", "The Security Operations team shall classify each incident raised from the SIEM or reported by staff as Critical, High, Medium or Low, based on its impact on client data, trading operations and regulatory obligations. Critical and High incidents shall be escalated to the Chief Information Security Officer immediately."),
                        ("3", "Regulatory Reporting", "Reportable cyber incidents shall be reported to CERT-In and to SEBI within twenty-four hours of the incident being detected. The report shall be submitted by the Point of Contact designated under Section 4 of the Information Security Policy (AS/ISP/01), in the format prescribed by the regulator. The report shall include the relevant logs retained under Section 2 of the Logging and Time Synchronisation Standard (AS/LOG/01). Updates shall be provided until the incident is closed."),
                        ("4", "Post-Incident Review", "A root-cause analysis shall be completed within fifteen working days of closing a Critical or High incident. Lessons learned shall be presented to the Technology Committee of the Board, and corrective actions shall be tracked to completion."),
                    ],
                },
            ],
        },
        {
            "name": "Logging and Monitoring",
            "introduction": "This chapter sets out the standards for log collection and retention, security monitoring and clock synchronisation across Arthveda ICT systems.",
            "policies": [
                {
                    "reference": "AS/LOG/01", "title": "Logging and Time Synchronisation Standard", "version": "1.4",
                    "effective_date": "2025-10-01", "review_frequency": "Annual",
                    "owner_role": "Head of IT Infrastructure", "approved_by": "Technology Committee",
                    "sections": [
                        ("1", "Purpose and Scope", "This standard sets out the logging, monitoring and time synchronisation requirements for all ICT systems operated by or for Arthveda, including vendor-hosted systems that process client data."),
                        ("2", "Log Collection and Retention", "All ICT systems, including the Back-office Client Master and the Trading OMS, shall forward security and application logs to the SIEM. Logs shall be retained in the SIEM for a rolling period of ninety days and stored in the AWS Mumbai region. Logs shall be protected against tampering and made available to the Chief Information Security Officer for incident investigation and regulatory requests."),
                        ("3", "Time Synchronisation", "All servers, network devices and applications shall synchronise their clocks with the internal NTP Servers of Arthveda. The internal NTP Servers shall synchronise with the public pool.ntp.org time servers. Clock drift of more than one second shall raise an alert in the SIEM."),
                        ("4", "Security Monitoring", "The Security Operations Centre shall monitor SIEM alerts twenty-four hours a day, seven days a week. Alerts shall be triaged and, where needed, raised as incidents and classified in accordance with Section 2 of the Cyber Incident Response Policy (AS/IRP/01)."),
                    ],
                },
            ],
        },
        {
            "name": "Data Protection",
            "introduction": "This chapter sets out how Arthveda processes, retains and disposes of personal data in line with the Digital Personal Data Protection Act, 2023.",
            "policies": [
                {
                    "reference": "AS/DP/01", "title": "Data Privacy and Retention Policy", "version": "2.1",
                    "effective_date": "2026-03-01", "review_frequency": "Annual",
                    "owner_role": "Data Protection Officer", "approved_by": "Board of Directors",
                    "sections": [
                        ("1", "Purpose and Scope", "This policy sets out how Arthveda collects, uses, stores and disposes of the personal data of clients and employees, in line with the Digital Personal Data Protection Act, 2023. It applies to all personal data processed by Arthveda or by vendors on its behalf."),
                        ("2", "Consent and Notice", "Before collecting personal data, Arthveda shall give the client a clear notice describing the personal data collected, the purpose of processing and the rights of the client. Consent shall be recorded with a date and time stamp in the Onboarding App, and the client shall be able to withdraw consent through the same channel."),
                        ("3", "Data Retention and Disposal", "Personal data shall be kept only as long as required for the purpose for which it was collected, or as required by law. Retention periods and disposal requirements are set out below."),
                        ("3.1", "Retention Periods", "KYC records and account documents held in the Document Management System and the Back-office Client Master shall be retained for eight years after the business relationship ends. Transaction records shall be retained for eight years. ICT system logs shall be retained as set out in Section 2 of the Logging and Time Synchronisation Standard (AS/LOG/01). This also applies to the records described in Section 4 of the Client Onboarding and KYC Policy (AS/KYC/01)."),
                        ("3.2", "Secure Disposal", "When the retention period ends, personal data in the Back-office Client Master and the Document Management System shall be deleted by an automated purge job, or securely destroyed in the case of physical records. Each purge run shall be logged and reviewed by the Data Protection Officer every quarter."),
                        ("4", "Data Principal Requests", "Requests from clients to access, correct or erase their personal data shall be logged in the Back-office Client Master and resolved within thirty days. Requests that conflict with a legal retention requirement shall be explained to the client in writing."),
                    ],
                },
            ],
        },
    ],
    "controls": [
        {"id": "CTL-KYC-01", "title": "PAN verification with Income Tax database", "description": "Verifies the PAN and name of every client against the Income Tax database during onboarding.", "type": "Preventive", "frequency": "Per onboarding", "key": True, "policy_refs": ["AS/KYC/01 s.2.2"], "applications": ["Onboarding App"], "owner_role": "Head of KYC Operations", "last_tested": "2026-09-15", "status": "Effective"},
        {"id": "CTL-KYC-02", "title": "India geolocation check for digital onboarding", "description": "Terminates onboarding sessions whose IP geolocation is outside India.", "type": "Preventive", "frequency": "Per session", "key": True, "policy_refs": ["AS/KYC/01 s.2.1"], "applications": ["Onboarding App", "VIPV Platform"], "owner_role": "Head of KYC Operations", "last_tested": "2026-09-15", "status": "Effective"},
        {"id": "CTL-KYC-03", "title": "VIPV liveness and spoof detection", "description": "Checks face liveness and detects spoofing attempts in every VIPV session.", "type": "Preventive", "frequency": "Per session", "key": True, "policy_refs": ["AS/KYC/01 s.2.3"], "applications": ["VIPV Platform"], "owner_role": "Head of KYC Operations", "last_tested": "2026-08-20", "status": "Effective"},
        {"id": "CTL-KYC-04", "title": "VIPV VPN and proxy blocking", "description": "Blocks VIPV sessions from known VPN, proxy and spoofed IP addresses.", "type": "Preventive", "frequency": "Per session", "key": True, "policy_refs": ["AS/KYC/01 s.2.3"], "applications": ["VIPV Platform"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-08-20", "status": "Effective"},
        {"id": "CTL-KYC-05", "title": "VIPV geo-tagging and tamper-proof recording", "description": "Records each VIPV session with live GPS coordinates and a time stamp, and stores the recording in the Document Management System.", "type": "Detective", "frequency": "Per session", "key": False, "policy_refs": ["AS/KYC/01 s.2.3"], "applications": ["VIPV Platform", "Document Management System"], "owner_role": "Head of KYC Operations", "last_tested": "2026-08-20", "status": "Effective"},
        {"id": "CTL-KYC-06", "title": "VIPV official presence and concurrent audit", "description": "Confirms that an authorised official attended each VIPV session, and samples sessions daily for concurrent audit.", "type": "Detective", "frequency": "Daily", "key": False, "policy_refs": ["AS/KYC/01 s.2.3"], "applications": ["VIPV Platform"], "owner_role": "Chief Compliance Officer", "last_tested": "2026-10-05", "status": "Effective"},
        {"id": "CTL-KYC-07", "title": "Mobile and email OTP verification", "description": "Sends one-time passwords to verify the mobile number and email of every client before activation.", "type": "Preventive", "frequency": "Per onboarding", "key": False, "policy_refs": ["AS/KYC/01 s.2.4"], "applications": ["Onboarding App", "SMS and Email Gateway"], "owner_role": "Head of KYC Operations", "last_tested": "2026-09-15", "status": "Effective"},
        {"id": "CTL-KYC-08", "title": "KRA upload timeline monitoring", "description": "Daily exception report of KYC records not uploaded to the KRA within three working days of KYC completion.", "type": "Detective", "frequency": "Daily", "key": True, "policy_refs": ["AS/KYC/01 s.3.1"], "applications": ["KRA Gateway", "Back-office Client Master"], "owner_role": "Head of KYC Operations", "last_tested": "2026-10-01", "status": "Effective"},
        {"id": "CTL-KYC-09", "title": "KRA validation tag review", "description": "Reviews attribute-wise validation tags on records fetched from the KRA and requests missing information from the client.", "type": "Preventive", "frequency": "Per onboarding", "key": False, "policy_refs": ["AS/KYC/01 s.3.2"], "applications": ["KRA Gateway"], "owner_role": "Principal Officer (PMLA)", "last_tested": "2026-10-01", "status": "Effective"},
        {"id": "CTL-KYC-10", "title": "KYC record retention rule", "description": "Applies the eight-year retention rule to KYC records held in the Document Management System.", "type": "Preventive", "frequency": "Continuous", "key": False, "policy_refs": ["AS/KYC/01 s.4", "AS/DP/01 s.3.1"], "applications": ["Document Management System"], "owner_role": "Data Protection Officer", "last_tested": "2026-07-10", "status": "Effective"},
        {"id": "CTL-ACC-01", "title": "Account closure checklist", "description": "Checklist confirming settlement of balances, closure in the client master and removal of trading access.", "type": "Preventive", "frequency": "Per request", "key": False, "policy_refs": ["AS/ACC/01 s.2"], "applications": ["Back-office Client Master", "Trading OMS"], "owner_role": "Head of KYC Operations", "last_tested": "2026-06-30", "status": "Effective"},
        {"id": "CTL-ACC-02", "title": "Dormant and incomplete account review", "description": "Monthly review that flags inactive accounts and archives incomplete applications after ninety days.", "type": "Detective", "frequency": "Monthly", "key": False, "policy_refs": ["AS/ACC/01 s.3"], "applications": ["Back-office Client Master"], "owner_role": "Head of KYC Operations", "last_tested": "2026-06-30", "status": "Effective"},
        {"id": "CTL-ISP-01", "title": "MFA and quarterly access review", "description": "Enforces multi-factor authentication and reviews user access to core systems every quarter.", "type": "Preventive", "frequency": "Quarterly", "key": True, "policy_refs": ["AS/ISP/01 s.2"], "applications": ["Back-office Client Master", "Trading OMS"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-10-15", "status": "Effective"},
        {"id": "CTL-ISP-02", "title": "Encryption at rest and in transit", "description": "Enforces AES-256 encryption at rest and TLS 1.2 or higher in transit for systems holding client data.", "type": "Preventive", "frequency": "Continuous", "key": True, "policy_refs": ["AS/ISP/01 s.3.1", "AS/ISP/01 s.3.2"], "applications": ["Back-office Client Master", "VIPV Platform"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-10-15", "status": "Effective"},
        {"id": "CTL-ISP-03", "title": "CERT-In Point of Contact register", "description": "Maintains the CERT-In Point of Contact details and records each update submitted to CERT-In.", "type": "Directive", "frequency": "On change", "key": False, "policy_refs": ["AS/ISP/01 s.4"], "applications": ["Document Management System"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-05-12", "status": "Effective"},
        {"id": "CTL-ISP-04", "title": "Annual cyber resilience audit", "description": "Independent annual audit of compliance with the SEBI Cyber Security and Cyber Resilience Framework.", "type": "Detective", "frequency": "Annual", "key": True, "policy_refs": ["AS/ISP/01 s.5"], "applications": ["Onboarding App", "VIPV Platform"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-03-31", "status": "Effective"},
        {"id": "CTL-TPR-01", "title": "Vendor security assessment", "description": "Security questionnaire and risk assessment before engagement, repeated every year for critical vendors.", "type": "Preventive", "frequency": "Annual", "key": False, "policy_refs": ["AS/TPR/01 s.2", "AS/TPR/01 s.3"], "applications": ["VIPV Platform", "SMS and Email Gateway"], "owner_role": "Head of Vendor Management", "last_tested": "2026-02-28", "status": "Effective"},
        {"id": "CTL-IRP-01", "title": "Regulatory incident reporting workflow", "description": "Workflow that prepares and submits incident reports to CERT-In and SEBI within twenty-four hours of detection.", "type": "Corrective", "frequency": "Per incident", "key": True, "policy_refs": ["AS/IRP/01 s.3"], "applications": ["SIEM"], "owner_role": "Chief Information Security Officer", "last_tested": "2025-12-10", "status": "Effective"},
        {"id": "CTL-LOG-01", "title": "Central log forwarding and retention", "description": "Forwards logs from ICT systems to the SIEM and retains them for ninety days.", "type": "Detective", "frequency": "Continuous", "key": True, "policy_refs": ["AS/LOG/01 s.2"], "applications": ["SIEM"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-09-01", "status": "Effective"},
        {"id": "CTL-LOG-02", "title": "NTP synchronisation monitoring", "description": "Synchronises the internal NTP Servers with pool.ntp.org and alerts on clock drift above one second.", "type": "Detective", "frequency": "Continuous", "key": False, "policy_refs": ["AS/LOG/01 s.3"], "applications": ["NTP Servers", "SIEM"], "owner_role": "Head of IT Infrastructure", "last_tested": "2026-09-01", "status": "Effective"},
        {"id": "CTL-LOG-03", "title": "24x7 security monitoring", "description": "Security Operations Centre monitoring and triage of SIEM alerts around the clock.", "type": "Detective", "frequency": "Continuous", "key": True, "policy_refs": ["AS/LOG/01 s.4"], "applications": ["SIEM"], "owner_role": "Chief Information Security Officer", "last_tested": "2026-09-01", "status": "Effective"},
        {"id": "CTL-DP-01", "title": "Consent capture and logging", "description": "Captures client consent with a time stamp in the Onboarding App and supports withdrawal of consent.", "type": "Preventive", "frequency": "Per onboarding", "key": False, "policy_refs": ["AS/DP/01 s.2"], "applications": ["Onboarding App"], "owner_role": "Data Protection Officer", "last_tested": "2026-08-01", "status": "Effective"},
        {"id": "CTL-DP-02", "title": "Automated purge job", "description": "Deletes personal data after the retention period ends and logs each purge run for quarterly review.", "type": "Preventive", "frequency": "Monthly", "key": False, "policy_refs": ["AS/DP/01 s.3.2"], "applications": ["Back-office Client Master", "Document Management System"], "owner_role": "Data Protection Officer", "last_tested": "2026-08-01", "status": "Partially effective"},
    ],
}

_REFERENCE_OTHER = re.compile(r"Section (\d+(?:\.\d+)*) of the [^()]+? \((AS/[A-Z]+/\d+)\)")
_REFERENCE_THIS = re.compile(r"Section (\d+(?:\.\d+)*) of this policy")


def _policy_code(reference: str) -> str:
    return reference.split("/")[1]


def _expected_references(text: str, own_code: str) -> list[str]:
    found = [(match.start(), f"SEC-{_policy_code(match.group(2))}-{match.group(1)}") for match in _REFERENCE_OTHER.finditer(text)]
    found += [(match.start(), f"SEC-{own_code}-{match.group(1)}") for match in _REFERENCE_THIS.finditer(text)]
    return [section_id for _, section_id in sorted(found)]


def _expected_systems(text: str, applications: list[dict]) -> list[str]:
    return [app["asset_id"] for app in applications if re.search(rf"\b{re.escape(app['name'])}\b", text)]


def build_graph(company: dict = COMPANY) -> dict:
    nodes: list[dict] = []
    relationships: list[dict] = []

    def add_node(label: str, properties: dict) -> None:
        nodes.append({"id": properties["id"], "label": label, "properties": properties})

    def add_rel(rel_type: str, start: str, end: str) -> None:
        relationships.append({"type": rel_type, "from": start, "to": end})

    owner_id_by_role = {owner["role"]: f'OWN-{owner["employee_id"]}' for owner in company["owners"]}
    system_id_by_name = {app["name"]: app["asset_id"] for app in company["applications"]}
    corporate = company["corporate"]
    org_id = "ORG-" + corporate["name"].split()[0].upper()

    add_node("Organization", {
        "id": org_id,
        "name": corporate["name"],
        "cin": corporate["cin"],
        "entity_types": [reg["type"] for reg in corporate["registrations"]],
        "registrations": [f'{reg["type"]}: {reg["number"]}' for reg in corporate["registrations"]],
        "registered_office": corporate["registered_office"],
        "hosting": corporate["hosting"],
        "description": corporate["business"],
    })

    for chapter_no, chapter in enumerate(company["chapters"], start=1):
        domain_id = f"DOM-{chapter_no:02d}"
        add_node("PolicyDomain", {"id": domain_id, "name": chapter["name"], "description": chapter["introduction"]})
        add_rel("HAS_DOMAIN", org_id, domain_id)

        for policy in chapter["policies"]:
            code = _policy_code(policy["reference"])
            policy_id = f'POL-{code}-{policy["reference"].split("/")[2]}'
            add_node("Policy", {
                "id": policy_id,
                "policy_no": policy["reference"],
                "title": policy["title"],
                "version": policy["version"],
                "effective_date": policy["effective_date"],
                "review_cycle": policy["review_frequency"],
                "approved_by": policy["approved_by"],
            })
            add_rel("HAS_POLICY", domain_id, policy_id)
            add_rel("OWNED_BY", policy_id, owner_id_by_role[policy["owner_role"]])

            labels = {no: f"{no} {title}" for no, title, _ in policy["sections"]}
            for section_no, title, text in policy["sections"]:
                parts = section_no.split(".")
                chain = [".".join(parts[: i + 1]) for i in range(len(parts))]
                section_id = f"SEC-{code}-{section_no}"
                add_node("PolicySection", {
                    "id": section_id,
                    "policy_id": policy_id,
                    "section_no": section_no,
                    "title": title,
                    "text": text,
                    "breadcrumb": " > ".join([policy["title"]] + [labels[no] for no in chain]),
                    "depth": len(parts),
                    "status": "Approved",
                    "updated_at": policy["effective_date"],
                })
                if len(parts) == 1:
                    add_rel("HAS_SECTION", policy_id, section_id)
                else:
                    add_rel("HAS_SUBSECTION", f'SEC-{code}-{".".join(parts[:-1])}', section_id)
                for system_id in _expected_systems(text, company["applications"]):
                    add_rel("GOVERNS", section_id, system_id)
                for ref_id in _expected_references(text, code):
                    add_rel("REFERENCES", section_id, ref_id)

    for app in company["applications"]:
        add_node("System", {
            "id": app["asset_id"],
            "name": app["name"],
            "category": app["category"],
            "criticality": app["criticality"],
            "stores_pii": app["stores_pii"],
            "hosting": app["hosting"],
            "description": app["description"],
        })
        add_rel("OWNED_BY", app["asset_id"], owner_id_by_role[app["owner_role"]])
        for dependency in app["depends_on"]:
            add_rel("DEPENDS_ON", app["asset_id"], dependency)

    for owner in company["owners"]:
        add_node("Owner", {
            "id": f'OWN-{owner["employee_id"]}',
            "employee_id": owner["employee_id"],
            "name": owner["name"],
            "role": owner["role"],
            "department": owner["department"],
            "email": owner["email"],
        })

    for control in company["controls"]:
        add_node("Control", {
            "id": control["id"],
            "name": control["title"],
            "description": control["description"],
            "control_type": control["type"],
            "frequency": control["frequency"],
            "key_control": control["key"],
            "status": control["status"],
            "last_tested": control["last_tested"],
        })
        for ref in control["policy_refs"]:
            reference, section_no = ref.split(" s.")
            add_rel("ENFORCED_BY", f"SEC-{_policy_code(reference)}-{section_no}", control["id"])
        for name in control["applications"]:
            add_rel("IMPLEMENTED_IN", control["id"], system_id_by_name[name])
        add_rel("OWNED_BY", control["id"], owner_id_by_role[control["owner_role"]])

    control_info = company["document_control"]
    return {
        "metadata": {
            "organization": corporate["name"],
            "document_reference": control_info["reference"],
            "version": control_info["version"],
            "date_of_issue": control_info["date_of_issue"],
        },
        "nodes": nodes,
        "relationships": relationships,
    }
