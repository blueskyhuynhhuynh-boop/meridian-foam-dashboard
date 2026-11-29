CREATE TABLE IF NOT EXISTS meridian_pd_v1_snapshot (
 snapshot_id CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
 as_of CHAR(7) NOT NULL,
 payload LONGTEXT NOT NULL,
 sales_count INT UNSIGNED NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS meridian_pd_v1_sale (
 snapshot_id CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 sale_id VARCHAR(80) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 month CHAR(7) NOT NULL,
 product CHAR(3) NOT NULL,
 customer CHAR(4) NOT NULL,
 kg DECIMAL(16,2) NOT NULL,
 price DECIMAL(16,2) NOT NULL,
 cost DECIMAL(16,2) NOT NULL,
 fixed DECIMAL(16,2) NOT NULL,
 PRIMARY KEY (snapshot_id, sale_id),
 CONSTRAINT meridian_pd_v1_sale_snapshot_fk FOREIGN KEY (snapshot_id)
   REFERENCES meridian_pd_v1_snapshot (snapshot_id)
) ENGINE=InnoDB;
