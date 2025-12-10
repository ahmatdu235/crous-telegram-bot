#!/usr/bin/env python3
"""
Module de gestion des paiements premium pour le bot CROUS
Support pour Stripe et PayPal
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
import asyncio

# Import conditionnel des bibliothèques de paiement
try:
    import stripe
    STRIPE_AVAILABLE = True
except ImportError:
    STRIPE_AVAILABLE = False
    stripe = None

try:
    from paypalcheckoutsdk.core import PayPalHttpClient, SandboxEnvironment, LiveEnvironment
    from paypalcheckoutsdk.orders import OrdersCreateRequest, OrdersCaptureRequest
    PAYPAL_AVAILABLE = True
except ImportError:
    PAYPAL_AVAILABLE = False
    PayPalHttpClient = None

logger = logging.getLogger(__name__)

class PaymentManager:
    """Gestionnaire des paiements premium"""
    
    def __init__(self, bot_instance=None):
        self.bot = bot_instance
        self.config = self.load_config()
        self.initialize_payment_providers()
        
    def load_config(self) -> Dict[str, Any]:
        """Charge la configuration des paiements"""
        config_file = "payment_config.json"
        default_config = {
            "premium_price": 5.00,  # 5€
            "premium_duration_days": 30,
            "payment_methods": ["simulated", "stripe", "paypal"],
            "active_payment_method": "simulated",
            "currency": "EUR",
            "stripe": {
                "secret_key": os.getenv("STRIPE_SECRET_KEY", ""),
                "public_key": os.getenv("STRIPE_PUBLIC_KEY", ""),
                "webhook_secret": os.getenv("STRIPE_WEBHOOK_SECRET", "")
            },
            "paypal": {
                "client_id": os.getenv("PAYPAL_CLIENT_ID", ""),
                "client_secret": os.getenv("PAYPAL_CLIENT_SECRET", ""),
                "mode": os.getenv("PAYPAL_MODE", "sandbox")
            }
        }
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                saved_config = json.load(f)
                # Mettre à jour avec les valeurs sauvegardées
                default_config.update(saved_config)
        except FileNotFoundError:
            # Sauvegarder la configuration par défaut
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=2)
        
        return default_config
    
    def save_config(self):
        """Sauvegarde la configuration"""
        with open("payment_config.json", 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2)
    
    def initialize_payment_providers(self):
        """Initialise les fournisseurs de paiement"""
        # Stripe
        if STRIPE_AVAILABLE and self.config["stripe"]["secret_key"]:
            stripe.api_key = self.config["stripe"]["secret_key"]
            logger.info("Stripe initialisé")
        elif STRIPE_AVAILABLE:
            logger.warning("Stripe disponible mais non configuré")
        
        # PayPal
        if PAYPAL_AVAILABLE and self.config["paypal"]["client_id"]:
            self.paypal_client = self.create_paypal_client()
            logger.info("PayPal initialisé")
        elif PAYPAL_AVAILABLE:
            logger.warning("PayPal disponible mais non configuré")
    
    def create_paypal_client(self):
        """Crée le client PayPal"""
        client_id = self.config["paypal"]["client_id"]
        client_secret = self.config["paypal"]["client_secret"]
        mode = self.config["paypal"]["mode"]
        
        if mode == "live":
            environment = LiveEnvironment(client_id=client_id, client_secret=client_secret)
        else:
            environment = SandboxEnvironment(client_id=client_id, client_secret=client_secret)
        
        return PayPalHttpClient(environment)
    
    async def create_payment_link(self, user_id: int, user_name: str, method: str = None) -> Tuple[bool, str, Dict]:
        """
        Crée un lien de paiement
        
        Returns:
            Tuple[success, message, payment_data]
        """
        if method is None:
            method = self.config["active_payment_method"]
        
        price = self.config["premium_price"]
        currency = self.config["currency"]
        
        payment_data = {
            "user_id": user_id,
            "user_name": user_name,
            "amount": price,
            "currency": currency,
            "method": method,
            "created_at": datetime.now().isoformat(),
            "status": "pending"
        }
        
        if method == "simulated":
            return True, "simulation", self.create_simulated_payment(payment_data)
        
        elif method == "stripe" and STRIPE_AVAILABLE:
            return await self.create_stripe_payment(payment_data)
        
        elif method == "paypal" and PAYPAL_AVAILABLE:
            return await self.create_paypal_payment(payment_data)
        
        else:
            return False, f"Méthode de paiement '{method}' non disponible", {}
    
    def create_simulated_payment(self, payment_data: Dict) -> Dict:
        """Crée un paiement simulé (pour tests)"""
        payment_id = f"sim_{int(datetime.now().timestamp())}"
        
        payment_data.update({
            "payment_id": payment_id,
            "checkout_url": "simulated://payment",
            "verification_code": f"TEST{payment_id[-6:]}",
            "expires_at": (datetime.now() + timedelta(hours=24)).isoformat()
        })
        
        # Sauvegarder le paiement
        self.save_payment(payment_data)
        
        return payment_data
    
    async def create_stripe_payment(self, payment_data: Dict) -> Tuple[bool, str, Dict]:
        """Crée un paiement Stripe"""
        try:
            price = self.config["premium_price"]
            currency = self.config["currency"].lower()
            
            # Convertir en centimes pour Stripe
            amount = int(price * 100)
            
            # Créer une session de checkout
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': currency,
                        'product_data': {
                            'name': 'Abonnement Premium CROUS Bot',
                            'description': f'Accès premium pour {payment_data["user_name"]}'
                        },
                        'unit_amount': amount,
                    },
                    'quantity': 1,
                }],
                mode='payment',
                success_url='https://t.me/crous_bot?start=payment_success',
                cancel_url='https://t.me/crous_bot?start=payment_cancel',
                client_reference_id=str(payment_data["user_id"]),
                metadata={
                    'user_id': str(payment_data["user_id"]),
                    'user_name': payment_data["user_name"]
                },
                expires_at=int((datetime.now() + timedelta(hours=24)).timestamp())
            )
            
            payment_data.update({
                "payment_id": session.id,
                "checkout_url": session.url,
                "expires_at": datetime.fromtimestamp(session.expires_at).isoformat()
            })
            
            self.save_payment(payment_data)
            
            return True, session.url, payment_data
            
        except Exception as e:
            logger.error(f"Erreur Stripe: {e}")
            return False, f"Erreur Stripe: {str(e)}", {}
    
    async def create_paypal_payment(self, payment_data: Dict) -> Tuple[bool, str, Dict]:
        """Crée un paiement PayPal"""
        try:
            price = self.config["premium_price"]
            currency = self.config["currency"]
            
            request = OrdersCreateRequest()
            request.prefer('return=representation')
            request.request_body({
                "intent": "CAPTURE",
                "purchase_units": [{
                    "reference_id": str(payment_data["user_id"]),
                    "amount": {
                        "currency_code": currency,
                        "value": f"{price:.2f}"
                    },
                    "description": f"Abonnement Premium pour {payment_data['user_name']}"
                }],
                "application_context": {
                    "brand_name": "CROUS Bot",
                    "user_action": "PAY_NOW",
                    "return_url": "https://t.me/crous_bot?start=payment_success",
                    "cancel_url": "https://t.me/crous_bot?start=payment_cancel"
                }
            })
            
            response = self.paypal_client.execute(request)
            
            payment_data.update({
                "payment_id": response.result.id,
                "checkout_url": next(link.href for link in response.result.links if link.rel == "approve"),
                "expires_at": (datetime.now() + timedelta(hours=24)).isoformat()
            })
            
            self.save_payment(payment_data)
            
            return True, payment_data["checkout_url"], payment_data
            
        except Exception as e:
            logger.error(f"Erreur PayPal: {e}")
            return False, f"Erreur PayPal: {str(e)}", {}
    
    async def verify_payment(self, payment_id: str, method: str = None) -> Tuple[bool, str, Dict]:
        """
        Vérifie si un paiement a été effectué
        
        Returns:
            Tuple[success, message, payment_data]
        """
        payment_data = self.load_payment(payment_id)
        
        if not payment_data:
            return False, "Paiement non trouvé", {}
        
        if method is None:
            method = payment_data.get("method", "simulated")
        
        if method == "simulated":
            return self.verify_simulated_payment(payment_data)
        
        elif method == "stripe" and STRIPE_AVAILABLE:
            return await self.verify_stripe_payment(payment_data)
        
        elif method == "paypal" and PAYPAL_AVAILABLE:
            return await self.verify_paypal_payment(payment_data)
        
        else:
            return False, "Méthode de vérification non disponible", {}
    
    def verify_simulated_payment(self, payment_data: Dict) -> Tuple[bool, str, Dict]:
        """Vérifie un paiement simulé"""
        # Pour la simulation, on vérifie simplement si le code est valide
        if payment_data.get("status") == "completed":
            return True, "Paiement déjà traité", payment_data
        
        # Simuler une vérification réussie
        payment_data["status"] = "completed"
        payment_data["completed_at"] = datetime.now().isoformat()
        payment_data["verified"] = True
        
        self.save_payment(payment_data)
        
        return True, "Paiement simulé accepté", payment_data
    
    async def verify_stripe_payment(self, payment_data: Dict) -> Tuple[bool, str, Dict]:
        """Vérifie un paiement Stripe"""
        try:
            session = stripe.checkout.Session.retrieve(payment_data["payment_id"])
            
            if session.payment_status == "paid":
                payment_data["status"] = "completed"
                payment_data["completed_at"] = datetime.now().isoformat()
                payment_data["verified"] = True
                
                self.save_payment(payment_data)
                return True, "Paiement confirmé", payment_data
            else:
                return False, "Paiement non complété", payment_data
                
        except Exception as e:
            logger.error(f"Erreur vérification Stripe: {e}")
            return False, f"Erreur de vérification: {str(e)}", {}
    
    async def verify_paypal_payment(self, payment_data: Dict) -> Tuple[bool, str, Dict]:
        """Vérifie un paiement PayPal"""
        try:
            request = OrdersCaptureRequest(payment_data["payment_id"])
            response = self.paypal_client.execute(request)
            
            if response.result.status == "COMPLETED":
                payment_data["status"] = "completed"
                payment_data["completed_at"] = datetime.now().isoformat()
                payment_data["verified"] = True
                
                self.save_payment(payment_data)
                return True, "Paiement confirmé", payment_data
            else:
                return False, f"Statut: {response.result.status}", payment_data
                
        except Exception as e:
            logger.error(f"Erreur vérification PayPal: {e}")
            return False, f"Erreur de vérification: {str(e)}", {}
    
    def save_payment(self, payment_data: Dict):
        """Sauvegarde les données de paiement"""
        payments_file = "payments.json"
        payments = self.load_all_payments()
        
        payment_id = payment_data.get("payment_id", f"unknown_{int(datetime.now().timestamp())}")
        payments[payment_id] = payment_data
        
        with open(payments_file, 'w', encoding='utf-8') as f:
            json.dump(payments, f, indent=2, ensure_ascii=False)
    
    def load_payment(self, payment_id: str) -> Optional[Dict]:
        """Charge les données d'un paiement"""
        payments = self.load_all_payments()
        return payments.get(payment_id)
    
    def load_all_payments(self) -> Dict:
        """Charge tous les paiements"""
        payments_file = "payments.json"
        try:
            with open(payments_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
    
    async def activate_premium(self, user_id: int, payment_data: Dict) -> bool:
        """Active le statut premium pour un utilisateur"""
        if not self.bot or user_id not in self.bot.users:
            logger.error(f"Utilisateur {user_id} non trouvé")
            return False
        
        duration_days = self.config["premium_duration_days"]
        end_date = datetime.now() + timedelta(days=duration_days)
        
        # Mettre à jour l'utilisateur
        self.bot.users[str(user_id)]["status"] = "premium"
        
        # Mettre à jour les abonnements
        self.bot.premium_subs[str(user_id)] = {
            "start_date": datetime.now().isoformat(),
            "end_date": end_date.isoformat(),
            "payment_method": payment_data.get("method", "unknown"),
            "payment_id": payment_data.get("payment_id"),
            "amount": payment_data.get("amount"),
            "currency": payment_data.get("currency"),
            "active": True
        }
        
        # Sauvegarder
        self.bot.save_users()
        self.bot.save_premium_subs()
        
        logger.info(f"Premium activé pour l'utilisateur {user_id}")
        
        # Envoyer une notification
        if self.bot:
            try:
                await self.bot.send_premium_confirmation(user_id, end_date)
            except AttributeError:
                # La méthode n'existe pas encore dans le bot principal
                pass
        
        return True
    
    async def handle_stripe_webhook(self, payload: bytes, sig_header: str) -> Tuple[bool, str]:
        """Gère les webhooks Stripe"""
        if not STRIPE_AVAILABLE:
            return False, "Stripe non disponible"
        
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, self.config["stripe"]["webhook_secret"]
            )
            
            if event['type'] == 'checkout.session.completed':
                session = event['data']['object']
                
                # Activer le premium
                user_id = int(session['client_reference_id'])
                payment_data = self.load_payment(session['id'])
                
                if payment_data:
                    await self.activate_premium(user_id, payment_data)
                    return True, "Premium activé via webhook"
            
            return True, "Webhook traité"
            
        except ValueError as e:
            return False, f"Payload invalide: {str(e)}"
        except stripe.error.SignatureVerificationError as e:
            return False, f"Signature invalide: {str(e)}"
        except Exception as e:
            return False, f"Erreur webhook: {str(e)}"

# Fonctions utilitaires
def format_price(amount: float, currency: str = "EUR") -> str:
    """Formate un prix"""
    symbol = "€" if currency == "EUR" else currency
    return f"{amount:.2f}{symbol}"

def get_premium_duration_days() -> int:
    """Retourne la durée de l'abonnement premium en jours"""
    manager = PaymentManager()
    return manager.config["premium_duration_days"]

def get_premium_price() -> str:
    """Retourne le prix formaté de l'abonnement premium"""
    manager = PaymentManager()
    price = manager.config["premium_price"]
    currency = manager.config["currency"]
    return format_price(price, currency)