-- ============================================================================
-- Hostel Complaint Management System Using Agentic AI
-- MySQL Seed Script for `hostel_complaints_db`
-- ============================================================================
-- Plain-text demo passwords for bcrypt hashes below:
--   Students (id 1..5): student@hostel.edu, etc. -> StudentPassword123!
--   Wardens  (id 6..7): warden@hostel.edu, etc.  -> WardenPassword123!
--   Staff    (id 8..11): plumbing.staff@hostel.edu, etc. -> StaffPassword123!
--
-- Safe to run multiple times on a fresh `hostel_complaints_db` schema without
-- foreign-key or duplicate-key errors.
-- ============================================================================

USE hostel_complaints_db;

-- ----------------------------------------------------------------------------
-- 1. Sample Users (5 Students, 2 Wardens, 4 Maintenance Staff)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO users
    (id, name, email, password_hash, role, department, hostel_block, room_number, phone, telegram_chat_id)
VALUES
    -- Students (5)
    (
        1,
        'Aarav Sharma',
        'student@hostel.edu',
        '$2b$12$okfy1StjWHY2ypFixYL8qeItiKLao9RPhBs1.8KzvhQoI70341chu',
        'student',
        NULL,
        'Block A',
        'A-104',
        '+919876543210',
        'tg_student_104'
    ),
    (
        2,
        'Priya Nair',
        'priya.nair@hostel.edu',
        '$2b$12$okfy1StjWHY2ypFixYL8qeItiKLao9RPhBs1.8KzvhQoI70341chu',
        'student',
        NULL,
        'Block B',
        'B-204',
        '+919876543211',
        'tg_student_204'
    ),
    (
        3,
        'Rohan Verma',
        'rohan.verma@hostel.edu',
        '$2b$12$okfy1StjWHY2ypFixYL8qeItiKLao9RPhBs1.8KzvhQoI70341chu',
        'student',
        NULL,
        'Block C',
        'C-312',
        '+919876543212',
        'tg_student_312'
    ),
    (
        4,
        'Sneha Kulkarni',
        'sneha.k@hostel.edu',
        '$2b$12$okfy1StjWHY2ypFixYL8qeItiKLao9RPhBs1.8KzvhQoI70341chu',
        'student',
        NULL,
        'Block A',
        'A-110',
        '+919876543213',
        NULL
    ),
    (
        5,
        'Kabir Mehta',
        'kabir.mehta@hostel.edu',
        '$2b$12$okfy1StjWHY2ypFixYL8qeItiKLao9RPhBs1.8KzvhQoI70341chu',
        'student',
        NULL,
        'Block C',
        'C-208',
        '+919876543214',
        NULL
    ),

    -- Wardens (2)
    (
        6,
        'Dr. Meera Nair (Chief Warden)',
        'warden@hostel.edu',
        '$2b$12$a9E./0DSJZcI7QgtI3k2JeIJWzX.dvwltyum0rbuoDA9z7oUkFTpu',
        'warden',
        'Hostel Administration',
        'Admin Block',
        'W-101',
        '+919876500001',
        'tg_chief_warden'
    ),
    (
        7,
        'Prof. Vikram Rao (Block B Warden)',
        'blockb.warden@hostel.edu',
        '$2b$12$a9E./0DSJZcI7QgtI3k2JeIJWzX.dvwltyum0rbuoDA9z7oUkFTpu',
        'warden',
        'Hostel Administration',
        'Block B',
        'W-B01',
        '+919876500002',
        'tg_blockb_warden'
    ),

    -- Maintenance Staff (6: Plumbing, Electrical, Mess, Wi-Fi, Housekeeping, Safety)
    (
        8,
        'Ramesh Yadav',
        'plumbing.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'Plumbing & Water Supply Department',
        'Plumbing & Water Supply Department',
        'STAFF-PLUMB',
        '+919876511001',
        NULL
    ),
    (
        9,
        'Suresh Patel',
        'electrical.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'Electrical Maintenance Department',
        'Electrical Maintenance Department',
        'STAFF-ELEC',
        '+919876511002',
        NULL
    ),
    (
        10,
        'Anita Deshmukh',
        'mess.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'Mess & Catering Committee',
        'Mess & Catering Committee',
        'STAFF-MESS',
        '+919876511003',
        NULL
    ),
    (
        11,
        'Karthik Iyer',
        'wifi.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'IT & Network Operations',
        'IT & Network Operations',
        'STAFF-WIFI',
        '+919876511004',
        NULL
    ),
    (
        12,
        'Lakshmi Devi',
        'housekeeping.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'Housekeeping & Sanitation Team',
        'Housekeeping & Sanitation Team',
        'STAFF-HK',
        '+919876511005',
        NULL
    ),
    (
        13,
        'Inspector Rajesh Singh',
        'safety.staff@hostel.edu',
        '$2b$12$DcDTT/89B18UW.O5vi7zpe9esp9S5p7.RpWgPJqcp0l7sTQLuOvEi',
        'staff',
        'Campus Security & Chief Warden Office',
        'Campus Security & Chief Warden Office',
        'STAFF-SEC',
        '+919876511006',
        NULL
    );

-- ----------------------------------------------------------------------------
-- 2. Sample Hostel Complaints (13 Complaints across all categories & states)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO complaints
    (
        id, student_id, title, description, source, category, priority, summary,
        is_sensitive, human_approved, approved_by, assigned_department,
        status, escalated_to_warden, deadline_at, langgraph_thread_id, created_at
    )
VALUES
    (
        1,
        1,
        'No water in Block A bathroom',
        'There is no water in my hostel bathroom since morning.',
        'web',
        'Plumbing',
        'High',
        'Complete water supply outage in Block A Room A-104 bathroom since morning.',
        FALSE,
        TRUE,
        NULL,
        'Plumbing & Water Supply Department',
        'Assigned',
        FALSE,
        NOW() + INTERVAL 4 HOUR,
        'complaint-seed-001',
        NOW() - INTERVAL 30 MINUTE
    ),
    (
        2,
        2,
        'Power failure & sparking switchboard',
        'Complete power failure and sparking switchboard in Block B Room 204.',
        'whatsapp',
        'Electrical',
        'High',
        'Hazardous sparking switchboard and complete power blackout in Block B Room 204.',
        FALSE,
        TRUE,
        NULL,
        'Electrical Maintenance Department',
        'Escalated',
        TRUE,
        NOW() - INTERVAL 3 HOUR,
        'complaint-seed-002',
        NOW() - INTERVAL 7 HOUR
    ),
    (
        3,
        1,
        'Frequent Wi-Fi disconnections on Block A 2nd floor',
        'Wi-Fi router on Block A 2nd floor disconnects every 10 minutes.',
        'web',
        'Wi-Fi',
        'Medium',
        'Block A 2nd floor Wi-Fi access point drops connections every 10 minutes.',
        FALSE,
        TRUE,
        NULL,
        'IT & Network Operations',
        'In Progress',
        FALSE,
        NOW() + INTERVAL 18 HOUR,
        'complaint-seed-003',
        NOW() - INTERVAL 6 HOUR
    ),
    (
        4,
        4,
        'Leaking drinking water cooler near mess hall',
        'Drinking water cooler near the mess hall is leaking and smells.',
        'telegram',
        'Mess',
        'Medium',
        'Water cooler near main mess hall has active leakage and foul odor.',
        FALSE,
        TRUE,
        NULL,
        'Mess & Catering Committee',
        'Assigned',
        FALSE,
        NOW() + INTERVAL 22 HOUR,
        'complaint-seed-004',
        NOW() - INTERVAL 2 HOUR
    ),
    (
        5,
        4,
        'Corridor lights and dustbins near Room 110',
        'Corridor lights and dustbins near Room 110 need cleaning.',
        'web',
        'Housekeeping',
        'Low',
        'Dusty corridor fixtures and overflowing dustbins outside Block A Room 110.',
        FALSE,
        TRUE,
        NULL,
        'Housekeeping & Sanitation Team',
        'Resolved',
        FALSE,
        NOW() + INTERVAL 36 HOUR,
        'complaint-seed-005',
        NOW() - INTERVAL 12 HOUR
    ),
    (
        6,
        3,
        'Harassment near Block C staircase',
        'Senior students are harassing first-year residents near the Block C staircase.',
        'web',
        'Safety',
        'High',
        'Sensitive report of senior students harassing first-year residents at Block C staircase.',
        TRUE,
        FALSE,
        NULL,
        NULL,
        'Awaiting Warden Approval',
        FALSE,
        NULL,
        'complaint-seed-006',
        NOW() - INTERVAL 20 MINUTE
    ),
    (
        7,
        5,
        'Urgent medical transport needed for roommate',
        'Roommate has a high fever and needs urgent medical transport.',
        'telegram',
        'Safety',
        'High',
        'Medical emergency: student in Block C Room 208 has high fever requiring urgent transport.',
        TRUE,
        FALSE,
        NULL,
        NULL,
        'Awaiting Warden Approval',
        FALSE,
        NULL,
        'complaint-seed-007',
        NOW() - INTERVAL 10 MINUTE
    ),
    (
        8,
        3,
        'Wobbling ceiling fan in Block C Room 312',
        'Ceiling fan in Block C Room 312 makes a loud grinding noise and wobbles.',
        'web',
        'Electrical',
        'Medium',
        'Ceiling fan bearing issue causing loud grinding noise and wobbling in Room C-312.',
        FALSE,
        TRUE,
        NULL,
        'Electrical Maintenance Department',
        'Assigned',
        FALSE,
        NOW() + INTERVAL 20 HOUR,
        'complaint-seed-008',
        NOW() - INTERVAL 4 HOUR
    ),
    (
        9,
        4,
        'Choked washbasin drain overflowing',
        'Choked washbasin drain overflowing onto bathroom floor in Block A Room 110.',
        'web',
        'Plumbing',
        'Medium',
        'Blocked washbasin drain causing greywater overflow in Block A Room 110.',
        FALSE,
        TRUE,
        NULL,
        'Plumbing & Water Supply Department',
        'Escalated',
        TRUE,
        NOW() - INTERVAL 5 HOUR,
        'complaint-seed-009',
        NOW() - INTERVAL 29 HOUR
    ),
    (
        10,
        2,
        'Late-night noise & trash outside Block B common room',
        'Late-night noise and uncollected trash bags outside Block B common room.',
        'web',
        'Housekeeping',
        'Low',
        'Uncollected garbage bags and late-night disturbance near Block B common room.',
        FALSE,
        FALSE,
        NULL,
        NULL,
        'Submitted',
        FALSE,
        NULL,
        'complaint-seed-010',
        NOW() - INTERVAL 5 MINUTE
    ),
    (
        11,
        5,
        'Spoiled food served in dinner mess',
        'Spoiled paneer curry served in dinner mess causing stomach upset among students.',
        'whatsapp',
        'Mess',
        'High',
        'Suspected food quality issue with spoiled paneer curry at dinner mess.',
        FALSE,
        TRUE,
        NULL,
        'Mess & Catering Committee',
        'In Progress',
        FALSE,
        NOW() + INTERVAL 3 HOUR,
        'complaint-seed-011',
        NOW() - INTERVAL 1 HOUR
    ),
    (
        12,
        5,
        'Broken window latch in Block C Room 208',
        'Window latch in Block C Room 208 is broken and will not stay closed.',
        'web',
        'Housekeeping',
        'Low',
        'Damaged window latch requiring minor carpentry repair in Room C-208.',
        FALSE,
        TRUE,
        NULL,
        'Housekeeping & Sanitation Team',
        'Assigned',
        FALSE,
        NOW() + INTERVAL 44 HOUR,
        'complaint-seed-012',
        NOW() - INTERVAL 4 HOUR
    ),
    (
        13,
        2,
        'Broken side gate lock at Block B',
        'Main hostel side gate lock broken at night leaving corridor unsecured.',
        'web',
        'Safety',
        'High',
        'Sensitive security issue: Block B side gate lock damaged overnight.',
        TRUE,
        TRUE,
        6,
        'Campus Security & Chief Warden Office',
        'Resolved',
        FALSE,
        NOW() + INTERVAL 2 HOUR,
        'complaint-seed-013',
        NOW() - INTERVAL 14 HOUR
    );

-- ----------------------------------------------------------------------------
-- 3. Sample Audit Trail (`complaint_logs`)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO complaint_logs (id, complaint_id, actor, action, details, created_at)
VALUES
    -- Complaint #1: Plumbing / High / Assigned
    (1,  1, 'Student',         'Submitted',                'Complaint submitted via web by Aarav Sharma (A-104).', NOW() - INTERVAL 30 MINUTE),
    (2,  1, 'LangGraph_Agent', 'Classified',               'Category=Plumbing, Priority=High, Sensitive=False | Water supply outage.', NOW() - INTERVAL 29 MINUTE),
    (3,  1, 'LangGraph_Agent', 'Assigned',                 'Routed to Plumbing & Water Supply Department (4h SLA).', NOW() - INTERVAL 29 MINUTE),

    -- Complaint #2: Electrical / High / Escalated (Overdue)
    (4,  2, 'Student',         'Submitted',                'Complaint submitted via whatsapp by Priya Nair (B-204).', NOW() - INTERVAL 7 HOUR),
    (5,  2, 'LangGraph_Agent', 'Classified',               'Category=Electrical, Priority=High, Sensitive=False | Sparking switchboard.', NOW() - INTERVAL 419 MINUTE),
    (6,  2, 'LangGraph_Agent', 'Assigned',                 'Routed to Electrical Maintenance Department (4h SLA).', NOW() - INTERVAL 419 MINUTE),
    (7,  2, 'LangGraph_Agent', 'Escalated',                'SLA deadline missed while status was Assigned. Urgent alert sent to Warden.', NOW() - INTERVAL 3 HOUR),

    -- Complaint #3: Wi-Fi / Medium / In Progress
    (8,  3, 'Student',         'Submitted',                'Complaint submitted via web by Aarav Sharma (A-104).', NOW() - INTERVAL 6 HOUR),
    (9,  3, 'LangGraph_Agent', 'Classified',               'Category=Wi-Fi, Priority=Medium, Sensitive=False | Router drops every 10m.', NOW() - INTERVAL 359 MINUTE),
    (10, 3, 'LangGraph_Agent', 'Assigned',                 'Routed to IT & Network Operations (24h SLA).', NOW() - INTERVAL 359 MINUTE),
    (11, 3, 'Maintenance_Staff', 'Status -> In Progress',  'Karthik Iyer inspected Block A 2nd floor AP firmware and power injector.', NOW() - INTERVAL 2 HOUR),

    -- Complaint #4: Mess / Medium / Assigned
    (12, 4, 'Student',         'Submitted',                'Complaint submitted via telegram by Sneha Kulkarni (A-110).', NOW() - INTERVAL 2 HOUR),
    (13, 4, 'LangGraph_Agent', 'Classified',               'Category=Mess, Priority=Medium, Sensitive=False | Cooler leaking.', NOW() - INTERVAL 119 MINUTE),
    (14, 4, 'LangGraph_Agent', 'Assigned',                 'Routed to Mess & Catering Committee (24h SLA).', NOW() - INTERVAL 119 MINUTE),

    -- Complaint #5: Housekeeping / Low / Resolved
    (15, 5, 'Student',         'Submitted',                'Complaint submitted via web by Sneha Kulkarni (A-110).', NOW() - INTERVAL 12 HOUR),
    (16, 5, 'LangGraph_Agent', 'Classified',               'Category=Housekeeping, Priority=Low, Sensitive=False | Corridor cleaning.', NOW() - INTERVAL 719 MINUTE),
    (17, 5, 'LangGraph_Agent', 'Assigned',                 'Routed to Housekeeping & Sanitation Team (48h SLA).', NOW() - INTERVAL 719 MINUTE),
    (18, 5, 'Maintenance_Staff', 'Status -> In Progress',  'Sanitation crew dispatched to Block A first floor corridor.', NOW() - INTERVAL 9 HOUR),
    (19, 5, 'Warden',          'Status -> Resolved',       'Corridor lights wiped and dustbins cleared and sanitized.', NOW() - INTERVAL 8 HOUR),

    -- Complaint #6: Safety / Sensitive / Awaiting Warden Approval (HITL paused)
    (20, 6, 'Student',         'Submitted',                'Complaint submitted via web by Rohan Verma (C-312).', NOW() - INTERVAL 20 MINUTE),
    (21, 6, 'LangGraph_Agent', 'Classified',               'Category=Safety, Priority=High, Sensitive=True | Harassment near Block C.', NOW() - INTERVAL 19 MINUTE),
    (22, 6, 'LangGraph_Agent', 'Awaiting Warden Approval', 'Sensitive complaint paused at Human-in-the-Loop gate; Warden alerted.', NOW() - INTERVAL 19 MINUTE),

    -- Complaint #7: Medical / Sensitive / Awaiting Warden Approval (HITL paused)
    (23, 7, 'Student',         'Submitted',                'Complaint submitted via telegram by Kabir Mehta (C-208).', NOW() - INTERVAL 10 MINUTE),
    (24, 7, 'LangGraph_Agent', 'Classified',               'Category=Safety, Priority=High, Sensitive=True | Urgent medical transport.', NOW() - INTERVAL 9 MINUTE),
    (25, 7, 'LangGraph_Agent', 'Awaiting Warden Approval', 'Sensitive medical emergency paused at HITL gate; Chief Warden notified.', NOW() - INTERVAL 9 MINUTE),

    -- Complaint #8: Electrical / Medium / Assigned
    (26, 8, 'Student',         'Submitted',                'Complaint submitted via web by Rohan Verma (C-312).', NOW() - INTERVAL 4 HOUR),
    (27, 8, 'LangGraph_Agent', 'Classified',               'Category=Electrical, Priority=Medium, Sensitive=False | Ceiling fan issue.', NOW() - INTERVAL 239 MINUTE),
    (28, 8, 'LangGraph_Agent', 'Assigned',                 'Routed to Electrical Maintenance Department (24h SLA).', NOW() - INTERVAL 239 MINUTE),

    -- Complaint #9: Plumbing / Medium / Escalated (Overdue)
    (29, 9, 'Student',         'Submitted',                'Complaint submitted via web by Sneha Kulkarni (A-110).', NOW() - INTERVAL 29 HOUR),
    (30, 9, 'LangGraph_Agent', 'Classified',               'Category=Plumbing, Priority=Medium, Sensitive=False | Choked washbasin drain.', NOW() - INTERVAL 1739 MINUTE),
    (31, 9, 'LangGraph_Agent', 'Assigned',                 'Routed to Plumbing & Water Supply Department (24h SLA).', NOW() - INTERVAL 1739 MINUTE),
    (32, 9, 'LangGraph_Agent', 'Escalated',                '24h SLA deadline exceeded; ticket escalated to Warden.', NOW() - INTERVAL 5 HOUR),

    -- Complaint #10: Housekeeping / Low / Submitted
    (33, 10, 'Student',        'Submitted',                'Complaint submitted via web by Priya Nair (B-204).', NOW() - INTERVAL 5 MINUTE),

    -- Complaint #11: Mess / High / In Progress
    (34, 11, 'Student',        'Submitted',                'Complaint submitted via whatsapp by Kabir Mehta (C-208).', NOW() - INTERVAL 1 HOUR),
    (35, 11, 'LangGraph_Agent', 'Classified',              'Category=Mess, Priority=High, Sensitive=False | Spoiled dinner mess item.', NOW() - INTERVAL 59 MINUTE),
    (36, 11, 'LangGraph_Agent', 'Assigned',                'Routed to Mess & Catering Committee (4h SLA).', NOW() - INTERVAL 59 MINUTE),
    (37, 11, 'Maintenance_Staff', 'Status -> In Progress', 'Anita Deshmukh quarantined batch and initiated kitchen hygiene audit.', NOW() - INTERVAL 25 MINUTE),

    -- Complaint #12: Housekeeping / Low / Assigned
    (38, 12, 'Student',        'Submitted',                'Complaint submitted via web by Kabir Mehta (C-208).', NOW() - INTERVAL 4 HOUR),
    (39, 12, 'LangGraph_Agent', 'Classified',              'Category=Housekeeping, Priority=Low, Sensitive=False | Broken window latch.', NOW() - INTERVAL 239 MINUTE),
    (40, 12, 'LangGraph_Agent', 'Assigned',                'Routed to Housekeeping & Sanitation Team (48h SLA).', NOW() - INTERVAL 239 MINUTE),

    -- Complaint #13: Safety / High / Resolved (Full HITL lifecycle completed)
    (41, 13, 'Student',        'Submitted',                'Complaint submitted via web by Priya Nair (B-204).', NOW() - INTERVAL 14 HOUR),
    (42, 13, 'LangGraph_Agent', 'Classified',              'Category=Safety, Priority=High, Sensitive=True | Side gate lock broken.', NOW() - INTERVAL 839 MINUTE),
    (43, 13, 'LangGraph_Agent', 'Awaiting Warden Approval', 'Paused at HITL gate awaiting Chief Warden review.', NOW() - INTERVAL 839 MINUTE),
    (44, 13, 'Warden',         'Warden Approved',          'Dr. Meera Nair approved immediate security routing.', NOW() - INTERVAL 13 HOUR),
    (45, 13, 'LangGraph_Agent', 'Assigned',                'Routed to Campus Security & Chief Warden Office (4h SLA).', NOW() - INTERVAL 13 HOUR),
    (46, 13, 'Warden',         'Status -> Resolved',       'Padlock replaced and night guard posted at Block B side gate.', NOW() - INTERVAL 10 HOUR);

-- ----------------------------------------------------------------------------
-- 4. Sample Notifications (for Student & Warden dashboards)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO notifications
    (id, user_id, complaint_id, channel, recipient, title, message, delivered, created_at)
VALUES
    (1, 1, 1, 'console', 'student@hostel.edu',
     'Complaint #1 Assigned (Plumbing / High)',
     'Your complaint has been routed to Plumbing & Water Supply Department (4h SLA).', TRUE, NOW() - INTERVAL 29 MINUTE),
    (2, 2, 2, 'whatsapp', 'priya.nair@hostel.edu',
     'Complaint #2 Escalated to Warden',
     'Your electrical complaint exceeded its 4h target resolution time and was escalated.', TRUE, NOW() - INTERVAL 3 HOUR),
    (3, 6, 2, 'telegram', 'warden@hostel.edu',
     '[URGENT ESCALATION] Complaint #2 Overdue',
     'Sparking switchboard in Block B Room 204 missed its 4h SLA deadline.', TRUE, NOW() - INTERVAL 3 HOUR),
    (4, 6, 6, 'telegram', 'warden@hostel.edu',
     '[ACTION REQUIRED] Sensitive Complaint #6',
     'Harassment report near Block C staircase is paused awaiting your approval.', TRUE, NOW() - INTERVAL 19 MINUTE),
    (5, 6, 7, 'telegram', 'warden@hostel.edu',
     '[ACTION REQUIRED] Sensitive Complaint #7',
     'Urgent medical transport request from Block C Room 208 awaits your approval.', TRUE, NOW() - INTERVAL 9 MINUTE),
    (6, 4, 5, 'console', 'sneha.k@hostel.edu',
     'Complaint #5 Update: Resolved',
     'Corridor lights wiped and dustbins cleared and sanitized.', TRUE, NOW() - INTERVAL 8 HOUR);
