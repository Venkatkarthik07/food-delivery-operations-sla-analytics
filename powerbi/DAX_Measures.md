# Power BI Data Model & DAX Measures Guide

This guide documents the Power BI star schema, DAX KPIs, slicers, and regional drill-through configuration for **Food Delivery Operations & SLA Analytics**.

## 1. Data Model
- Fact table: `DeliveryOrders` (`data/processed/delivery_sla_cleaned.csv`)
- Dimension keys: `city`, `delivery_zone`, `cuisine_type`, `vehicle_type`, `demand_window`, `order_date`.

## 2. Core DAX Measures

```dax
Total Orders =
COUNTROWS(DeliveryOrders)

Fulfilled Orders =
CALCULATE(
    COUNTROWS(DeliveryOrders),
    DeliveryOrders[order_status] = "Delivered"
)

Cancelled Orders =
CALCULATE(
    COUNTROWS(DeliveryOrders),
    DeliveryOrders[order_status] = "Cancelled"
)

Order Fulfillment Rate % =
DIVIDE([Fulfilled Orders], [Total Orders], 0)

Cancellation Rate % =
DIVIDE([Cancelled Orders], [Total Orders], 0)

Average Delivery Time (Mins) =
CALCULATE(
    AVERAGE(DeliveryOrders[total_delivery_mins]),
    DeliveryOrders[order_status] = "Delivered"
)

Average Kitchen Prep (Mins) =
CALCULATE(
    AVERAGE(DeliveryOrders[kitchen_prep_mins]),
    DeliveryOrders[order_status] = "Delivered"
)

Average Rider Dispatch (Mins) =
CALCULATE(
    AVERAGE(DeliveryOrders[rider_dispatch_mins]),
    DeliveryOrders[order_status] = "Delivered"
)

SLA Compliance % =
DIVIDE(
    CALCULATE(
        COUNTROWS(DeliveryOrders),
        DeliveryOrders[order_status] = "Delivered",
        DeliveryOrders[is_sla_compliant] = 1
    ),
    [Fulfilled Orders],
    0
)

Peak-Hour Demand Orders =
CALCULATE(
    COUNTROWS(DeliveryOrders),
    DeliveryOrders[demand_window] IN {"Lunch Peak", "Dinner Peak"}
)
```

## 3. Slicers & Regional Drill-Through
- **Slicers**: `city`, `delivery_zone`, `demand_window`, `cuisine_type`, `vehicle_type`.
- **Regional Drill-Through Page**: Drill through on `city` and `delivery_zone` to inspect kitchen prep vs rider dispatch bottlenecks by `order_hour` and top delayed restaurants.
