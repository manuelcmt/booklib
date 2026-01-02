-- Booklib Database Schema
-- Digital assets table for managing downloadable books

CREATE TABLE IF NOT EXISTS digital_assets (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(255) UNIQUE NOT NULL,  -- WordPress/WooCommerce product ID or ISBN
    file_key VARCHAR(500) NOT NULL,            -- S3/R2 object key (file path)
    title VARCHAR(500),                        -- Book title for reference
    release_date TIMESTAMP,                    -- When the book becomes available for download
    active BOOLEAN DEFAULT true,               -- Soft delete flag
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for fast product_id lookups
CREATE INDEX idx_product_id ON digital_assets(product_id) WHERE active = true;

-- Index for release date queries
CREATE INDEX idx_release_date ON digital_assets(release_date);

-- Trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_digital_assets_updated_at 
    BEFORE UPDATE ON digital_assets 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Insert sample data for development
-- Note: These are placeholder entries. Upload actual files via admin API or S3
INSERT INTO digital_assets (product_id, file_key, title, release_date, active) 
VALUES 
    ('TEST-AVAILABLE-001', 'available-book.txt', 'Test Book - Available Now', NOW() - INTERVAL '1 day', true),
    ('TEST-PREORDER-001', 'preorder-book.txt', 'Test Book - Pre-order', NOW() + INTERVAL '30 days', true)
ON CONFLICT (product_id) DO NOTHING;

-- Display inserted data
SELECT * FROM digital_assets ORDER BY created_at;
