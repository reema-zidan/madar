PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS site_content (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    content_json TEXT NOT NULL CHECK (json_valid(content_json)),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS section_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    settings_json TEXT NOT NULL CHECK (json_valid(settings_json)),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS media_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    settings_json TEXT NOT NULL CHECK (json_valid(settings_json)),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE,
    description TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_services_active_order
    ON services (is_active, sort_order);

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE,
    description TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_courses_active_order
    ON courses (is_active, sort_order);

CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'in_progress', 'resolved')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_inquiries_status_created
    ON inquiries (status, created_at);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL DEFAULT 'member'
        CHECK (role IN ('admin', 'editor', 'member')),
    status TEXT NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'inactive')),
    password_hash TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO site_content (id, content_json)
VALUES (1, '{"heroEyebrow":"مدار تك | خانيونس","heroTitle":"مساحتك للتعلم، التطور، وصناعة الفرص","heroDescription":"بيئة تعليمية وتدريبية تساعدك على تطوير مهاراتك، واكتساب الخبرات العملية، والانطلاق نحو فرص جديدة.","aboutTitle":"من نحن","aboutDescription":"مدار تك مؤسسة تعليمية وتدريبية تسعى إلى ربط المعرفة الأكاديمية بالتطبيق العملي من خلال تقديم برامج تدريبية وأنشطة تعليمية تساعد الشباب على تطوير قدراتهم ومواكبة متطلبات سوق العمل.","vision":"أن نكون بيئة تعليمية وتدريبية تساهم في بناء جيل يمتلك المعرفة والمهارة والقدرة على صناعة الفرص.","mission":"توفير فرص تعليم وتدريب نوعية تساعد الأفراد على اكتشاف إمكاناتهم وتطوير مهاراتهم وتحويل المعرفة إلى تطبيق عملي.","servicesTitle":"خدماتنا","programsTitle":"البرامج التدريبية","workTitle":"طريقة عملنا","whyTitle":"لماذا مدار تك؟","program1Title":"Front-End Development","program1Description":"تعلم أساسيات تطوير واجهات المواقع الإلكترونية.","program2Title":"Artificial Intelligence","program2Description":"التعرف على أدوات الذكاء الاصطناعي وتطبيقاتها العملية.","program3Title":"Digital Skills","program3Description":"تطوير المهارات الرقمية واستخدام الأدوات التقنية.","footerAddress":"خانيونس - بجانب المحكمة الشرعية","footerEmail":"madartech1@gmail.com"}');

INSERT OR IGNORE INTO section_settings (id, settings_json)
VALUES (1, '{"navbar":true,"hero":true,"about":true,"services":true,"programs":true,"howWeWork":true,"whyMadar":true,"footer":true}');

INSERT OR IGNORE INTO media_settings (id, settings_json)
VALUES (1, '{}');

INSERT OR IGNORE INTO courses (title, description, sort_order)
VALUES
    ('Front-End Development', 'تعلم أساسيات تطوير واجهات المواقع الإلكترونية.', 1),
    ('Artificial Intelligence', 'التعرف على أدوات الذكاء الاصطناعي وتطبيقاتها العملية.', 2),
    ('Digital Skills', 'تطوير المهارات الرقمية واستخدام الأدوات التقنية.', 3);

INSERT OR IGNORE INTO services (title, description, sort_order)
VALUES
    ('التدريب والتطوير', 'برامج ودورات تدريبية عملية.', 1),
    ('مساحات العمل المشترك', 'بيئة عمل متكاملة للطلاب والمحترفين.', 2),
    ('قاعات التدريب', 'قاعات مجهزة للورش والدورات.', 3),
    ('الأنشطة التعليمية', 'فعاليات ولقاءات تعليمية ومجتمعية.', 4);

INSERT OR IGNORE INTO users (name, email, role, status)
VALUES
    ('أحمد محمد', 'ahmed.mohammed@example.test', 'admin', 'active'),
    ('سارة علي', 'sara.ali@example.test', 'editor', 'active'),
    ('يوسف خالد', 'yousef.khaled@example.test', 'member', 'active'),
    ('نور حسن', 'nour.hassan@example.test', 'member', 'inactive');
