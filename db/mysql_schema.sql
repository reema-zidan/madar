CREATE TABLE IF NOT EXISTS site_content (
    id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    content_json LONGTEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS section_settings (
    id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    settings_json LONGTEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS media_settings (
    id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    settings_json LONGTEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS services (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_services_active_order (is_active, sort_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS courses (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_courses_active_order (is_active, sort_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS inquiries (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(320) NOT NULL,
    phone VARCHAR(64) NOT NULL,
    message TEXT NOT NULL,
    status ENUM('new', 'in_progress', 'resolved') NOT NULL DEFAULT 'new',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_inquiries_status_created (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE,
    role ENUM('admin', 'editor', 'member') NOT NULL DEFAULT 'member',
    status ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    password_hash VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO site_content (id, content_json)
VALUES (1, '{"heroEyebrow":"مدار تك | خانيونس","heroTitle":"مساحتك للتعلم، التطور، وصناعة الفرص","heroDescription":"بيئة تعليمية وتدريبية تساعدك على تطوير مهاراتك، واكتساب الخبرات العملية، والانطلاق نحو فرص جديدة.","aboutTitle":"من نحن","aboutDescription":"مدار تك مؤسسة تعليمية وتدريبية تسعى إلى ربط المعرفة الأكاديمية بالتطبيق العملي من خلال تقديم برامج تدريبية وأنشطة تعليمية تساعد الشباب على تطوير قدراتهم ومواكبة متطلبات سوق العمل.","vision":"أن نكون بيئة تعليمية وتدريبية تساهم في بناء جيل يمتلك المعرفة والمهارة والقدرة على صناعة الفرص.","mission":"توفير فرص تعليم وتدريب نوعية تساعد الأفراد على اكتشاف إمكاناتهم وتطوير مهاراتهم وتحويل المعرفة إلى تطبيق عملي.","servicesTitle":"خدماتنا","programsTitle":"البرامج التدريبية","workTitle":"طريقة عملنا","whyTitle":"لماذا مدار تك؟","program1Title":"Front-End Development","program1Description":"تعلم أساسيات تطوير واجهات المواقع الإلكترونية.","program2Title":"Artificial Intelligence","program2Description":"التعرف على أدوات الذكاء الاصطناعي وتطبيقاتها العملية.","program3Title":"Digital Skills","program3Description":"تطوير المهارات الرقمية واستخدام الأدوات التقنية.","footerAddress":"خانيونس - بجانب المحكمة الشرعية","footerEmail":"madartech1@gmail.com"}');

INSERT IGNORE INTO section_settings (id, settings_json)
VALUES (1, '{"navbar":true,"hero":true,"about":true,"services":true,"programs":true,"howWeWork":true,"whyMadar":true,"footer":true}');

INSERT IGNORE INTO media_settings (id, settings_json)
VALUES (1, '{}');

INSERT IGNORE INTO courses (title, description, sort_order)
VALUES
    ('Front-End Development', 'تعلم أساسيات تطوير واجهات المواقع الإلكترونية.', 1),
    ('Artificial Intelligence', 'التعرف على أدوات الذكاء الاصطناعي وتطبيقاتها العملية.', 2),
    ('Digital Skills', 'تطوير المهارات الرقمية واستخدام الأدوات التقنية.', 3);

INSERT IGNORE INTO services (title, description, sort_order)
VALUES
    ('التدريب والتطوير', 'برامج ودورات تدريبية عملية.', 1),
    ('مساحات العمل المشترك', 'بيئة عمل متكاملة للطلاب والمحترفين.', 2),
    ('قاعات التدريب', 'قاعات مجهزة للورش والدورات.', 3),
    ('الأنشطة التعليمية', 'فعاليات ولقاءات تعليمية ومجتمعية.', 4);

INSERT IGNORE INTO users (name, email, role, status)
VALUES
    ('أحمد محمد', 'ahmed.mohammed@example.test', 'admin', 'active'),
    ('سارة علي', 'sara.ali@example.test', 'editor', 'active'),
    ('يوسف خالد', 'yousef.khaled@example.test', 'member', 'active'),
    ('نور حسن', 'nour.hassan@example.test', 'member', 'inactive');
