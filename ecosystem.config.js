module.exports = {
  apps: [
    {
      name: 'fedipr-api',
      script: 'start_system.py',
      interpreter: 'python',
      args: '',
      cwd: __dirname,
      env: {
        PORT: '8001',
        LOG_LEVEL: 'info',
        PYTHONPATH: __dirname,
      },
      watch: false,
      autorestart: true,
      max_restarts: 10,
      restart_delay: 5000,
      time: true,
    },
  ],
};
