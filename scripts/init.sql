-- Initialize database extensions and basic setup
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create indexes for better performance (will be created by Alembic migrations)
-- This file can be used for any initial database setup that's not handled by migrations