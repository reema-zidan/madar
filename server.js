const express = require('express');
const mysql = require('mysql2/promise');
const fs = require('fs');
const path = require('path');

const app = express();
app.use(express.json({ limit: '2mb' }));

const databaseConfig = {
  host: process.env.DB_HOST || '127.0.0.1',
  port: Number(process.env.DB_PORT || 3307),
  user: process.env.DB_USER || 'root',
  password: process.env.DB_PASSWORD || '',
  database: process.env.DB_NAME || 'madar_tech',
  charset: 'utf8mb4'
};

const settingTables = {
  content: 'site_content',
  sections: 'section_settings',
  media: 'media_settings'
};

const settingColumns = {
  content: 'content_json',
  sections: 'settings_json',
  media: 'settings_json'
};

function dashboardAuthorizationUnavailable(res) {
  return res.status(403).json({
    error: 'Dashboard authorization is unavailable on the Node/MySQL server; use the Python server'
  });
}

function parseJsonValue(value) {
  if (typeof value === 'string') {
    try {
      return JSON.parse(value);
    } catch {
      return {};
    }
  }
  return value && typeof value === 'object' ? value : {};
}

async function initializeDatabase() {
  const { database: databaseName, ...serverConfig } = databaseConfig;
  if (!/^[A-Za-z0-9_]+$/.test(databaseName)) {
    throw new Error('DB_NAME may contain only letters, numbers, and underscores');
  }
  const connection = await mysql.createConnection(serverConfig);

  try {
    await connection.query(
      `CREATE DATABASE IF NOT EXISTS \`${databaseName}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`
    );
  } finally {
    await connection.end();
  }

  const database = mysql.createPool({
    ...databaseConfig,
    waitForConnections: true,
    connectionLimit: 10,
    queueLimit: 0
  });
  const schema = fs.readFileSync(path.join(__dirname, 'db', 'mysql_schema.sql'), 'utf8');

  try {
    for (const statement of schema.split(';').map(value => value.trim()).filter(Boolean)) {
      await database.query(statement);
    }
  } catch (error) {
    await database.end();
    throw error;
  }

  return database;
}

async function start() {
  const database = await initializeDatabase();

  app.get('/api/settings/:kind', async (req, res, next) => {
    const kind = req.params.kind;
    if (!settingTables[kind]) return res.status(404).json({ error: 'Unknown setting type' });

    try {
      const [rows] = await database.query(
        `SELECT ${settingColumns[kind]} AS value FROM ${settingTables[kind]} WHERE id = 1`
      );
      res.json(rows.length ? parseJsonValue(rows[0].value) : {});
    } catch (error) {
      next(error);
    }
  });

  app.put('/api/settings/:kind', (req, res) => {
    const kind = req.params.kind;
    if (!settingTables[kind]) return res.status(404).json({ error: 'Unknown setting type' });
    return dashboardAuthorizationUnavailable(res);
  });

  app.get('/api/courses', async (req, res, next) => {
    try {
      const [rows] = await database.query(
        'SELECT id, title, description, sort_order, is_active FROM courses WHERE is_active = TRUE ORDER BY sort_order, id'
      );
      res.json(rows);
    } catch (error) {
      next(error);
    }
  });

  app.get('/api/services', async (req, res, next) => {
    try {
      const [rows] = await database.query(
        'SELECT id, title, description, sort_order, is_active FROM services WHERE is_active = TRUE ORDER BY sort_order, id'
      );
      res.json(rows);
    } catch (error) {
      next(error);
    }
  });

  app.get('/api/inquiries', (req, res) => {
    return dashboardAuthorizationUnavailable(res);
  });

  app.get('/api/users', (req, res) => {
    return dashboardAuthorizationUnavailable(res);
  });

  app.post('/api/inquiries', async (req, res, next) => {
    const { name, email, phone, message } = req.body || {};
    if (![name, email, phone, message].every(value => typeof value === 'string' && value.trim())) {
      return res.status(400).json({ error: 'Name, email, phone, and message are required' });
    }

    try {
      const [result] = await database.query(
        'INSERT INTO inquiries (name, email, phone, message) VALUES (?, ?, ?, ?)',
        [name.trim(), email.trim(), phone.trim(), message.trim()]
      );
      res.status(201).json({ id: result.insertId });
    } catch (error) {
      next(error);
    }
  });

  app.use('/db', (req, res) => res.sendStatus(404));
  app.use(express.static(__dirname));

  app.use((error, req, res, next) => {
    console.error(error);
    res.status(500).json({ error: 'Database operation failed' });
  });

  const port = Number(process.env.PORT || 3000);
  app.listen(port, () => console.log(`Madar Tech is running at http://localhost:${port}`));
}

start().catch(error => {
  console.error('Failed to initialize MySQL:', error);
  process.exitCode = 1;
});
