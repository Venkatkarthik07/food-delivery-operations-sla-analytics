-- Food Delivery Operations & SLA Analytics
-- MySQL Schema, Multi-Table Joins, SLA Compliance Views & Bottleneck Queries

CREATE DATABASE IF NOT EXISTS food_delivery_analytics;
USE food_delivery_analytics;

DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS restaurants;
DROP TABLE IF EXISTS delivery_partners;

CREATE TABLE restaurants (
    restaurant_id VARCHAR(20) PRIMARY KEY,
    restaurant_name VARCHAR(100) NOT NULL,
    city VARCHAR(50) NOT NULL,
    zone VARCHAR(50) NOT NULL,
    cuisine_type VARCHAR(50) NOT NULL,
    target_prep_mins INT NOT NULL DEFAULT 18
);

CREATE TABLE delivery_partners (
    partner_id VARCHAR(20) PRIMARY KEY,
    city VARCHAR(50) NOT NULL,
    vehicle_type VARCHAR(30) NOT NULL,
    partner_rating DECIMAL(3, 2) NOT NULL,
    shift_type VARCHAR(30) NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(25) PRIMARY KEY,
    order_timestamp DATETIME NOT NULL,
    restaurant_id VARCHAR(20) NOT NULL,
    partner_id VARCHAR(20) NULL,
    city VARCHAR(50) NOT NULL,
    delivery_zone VARCHAR(50) NOT NULL,
    order_status ENUM('Delivered', 'Cancelled') NOT NULL,
    cancellation_reason VARCHAR(80) NULL,
    kitchen_prep_mins DECIMAL(6, 2) NULL,
    rider_dispatch_mins DECIMAL(6, 2) NULL,
    transit_mins DECIMAL(6, 2) NULL,
    total_delivery_mins DECIMAL(6, 2) NULL,
    sla_target_mins INT NOT NULL DEFAULT 40,
    order_value DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (restaurant_id) REFERENCES restaurants(restaurant_id),
    FOREIGN KEY (partner_id) REFERENCES delivery_partners(partner_id)
);

-- 1. Executive Operational KPIs View
CREATE OR REPLACE VIEW v_delivery_executive_kpis AS
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN order_status = 'Delivered' THEN 1 ELSE 0 END) AS fulfilled_orders,
    SUM(CASE WHEN order_status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled_orders,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN 1 ELSE 0 END) * 100, 2) AS order_fulfillment_rate_pct,
    ROUND(AVG(CASE WHEN order_status = 'Cancelled' THEN 1 ELSE 0 END) * 100, 2) AS cancellation_rate_pct,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN total_delivery_mins END), 2) AS avg_delivery_time_mins,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN kitchen_prep_mins END), 2) AS avg_kitchen_prep_mins,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN rider_dispatch_mins END), 2) AS avg_rider_dispatch_mins,
    ROUND(
        AVG(CASE
            WHEN order_status = 'Delivered' AND total_delivery_mins <= sla_target_mins THEN 1
            WHEN order_status = 'Delivered' THEN 0
        END) * 100,
        2
    ) AS sla_compliance_pct
FROM orders;

-- 2. Regional & City SLA Drill-Through View
CREATE OR REPLACE VIEW v_city_zone_sla_summary AS
SELECT
    o.city,
    o.delivery_zone,
    COUNT(*) AS total_orders,
    ROUND(AVG(CASE WHEN o.order_status = 'Delivered' THEN 1 ELSE 0 END) * 100, 2) AS fulfillment_rate_pct,
    ROUND(AVG(CASE WHEN o.order_status = 'Cancelled' THEN 1 ELSE 0 END) * 100, 2) AS cancellation_rate_pct,
    ROUND(AVG(CASE WHEN o.order_status = 'Delivered' THEN o.kitchen_prep_mins END), 2) AS avg_prep_mins,
    ROUND(AVG(CASE WHEN o.order_status = 'Delivered' THEN o.rider_dispatch_mins END), 2) AS avg_dispatch_mins,
    ROUND(AVG(CASE WHEN o.order_status = 'Delivered' THEN o.total_delivery_mins END), 2) AS avg_total_mins,
    ROUND(
        AVG(CASE
            WHEN o.order_status = 'Delivered' AND o.total_delivery_mins <= o.sla_target_mins THEN 1
            WHEN o.order_status = 'Delivered' THEN 0
        END) * 100,
        2
    ) AS on_time_sla_pct
FROM orders o
JOIN restaurants r ON o.restaurant_id = r.restaurant_id
LEFT JOIN delivery_partners dp ON o.partner_id = dp.partner_id
GROUP BY o.city, o.delivery_zone
ORDER BY on_time_sla_pct ASC;

-- 3. Peak-Hour Zone Demand & Bottleneck Identification
CREATE OR REPLACE VIEW v_peak_hour_zone_demand AS
SELECT
    city,
    delivery_zone,
    HOUR(order_timestamp) AS order_hour,
    CASE
        WHEN HOUR(order_timestamp) BETWEEN 12 AND 14 THEN 'Lunch Peak'
        WHEN HOUR(order_timestamp) BETWEEN 19 AND 22 THEN 'Dinner Peak'
        ELSE 'Off-Peak'
    END AS demand_window,
    COUNT(*) AS order_volume,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN rider_dispatch_mins END), 2) AS avg_dispatch_delay_mins,
    ROUND(AVG(CASE WHEN order_status = 'Delivered' THEN kitchen_prep_mins END), 2) AS avg_kitchen_prep_mins
FROM orders
GROUP BY city, delivery_zone, HOUR(order_timestamp), demand_window
ORDER BY order_volume DESC;
