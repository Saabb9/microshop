from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import httpx

app = FastAPI(title="Order Service", version="1.0.0")

# URL interne Kubernetes pour appeler le product-service
PRODUCT_SERVICE_URL = "http://product-service"

# --- Modèles ---
class OrderItem(BaseModel):
    product_id: int
    quantity: int

class Order(BaseModel):
    id: Optional[int] = None
    customer_name: str
    items: List[OrderItem]
    status: str = "pending"
    total_price: float = 0.0

# --- Base de données en mémoire ---
orders_db = []
next_id = 1

# --- Routes ---
@app.get("/")
def root():
    return {"service": "order-service", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/orders", response_model=List[Order])
def get_orders():
    return orders_db

@app.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: int):
    for o in orders_db:
        if o.id == order_id:
            return o
    raise HTTPException(status_code=404, detail="Commande non trouvée")

@app.post("/orders", response_model=Order, status_code=201)
async def create_order(order: Order):
    global next_id
    total = 0.0

    # Appel au product-service pour vérifier chaque produit
    async with httpx.AsyncClient() as client:
        for item in order.items:
            try:
                response = await client.get(
                    f"{PRODUCT_SERVICE_URL}/products/{item.product_id}"
                )
                if response.status_code == 404:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Produit {item.product_id} non trouvé"
                    )
                product = response.json()
                total += product["price"] * item.quantity
            except httpx.ConnectError:
                raise HTTPException(
                    status_code=503,
                    detail="Product service indisponible"
                )

    order.id = next_id
    order.total_price = round(total, 2)
    order.status = "confirmed"
    next_id += 1
    orders_db.append(order)
    return order

@app.delete("/orders/{order_id}")
def delete_order(order_id: int):
    for i, o in enumerate(orders_db):
        if o.id == order_id:
            orders_db.pop(i)
            return {"message": "Commande supprimée"}
    raise HTTPException(status_code=404, detail="Commande non trouvée")