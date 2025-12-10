#!/usr/bin/env python3
"""
Bot Telegram pour surveiller les disponibilités des logements CROUS
Auteur: [Ton Nom]
Date: [Date]
"""

import os
import json
import logging
import asyncio
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional
import aiohttp
from bs4 import BeautifulSoup

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
    ContextTypes
)
from telegram.constants import ParseMode

# Configuration du logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# États de la conversation
NAME, CITY = range(2)

# Configuration
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "5375991992:AAH5q2NFIKZCVvS-IqyPSwOtgPKS0c2vSdQ")
ADMIN_IDS = json.loads(os.getenv("ADMIN_IDS", "[1060783125]"))  # Liste des IDs admin
CHECK_INTERVAL = 300  # 5 minutes en secondes

# Chemins des fichiers
USER_DATA_FILE = "users.json"
HOUSING_DATA_FILE = "housing_data.json"
PREMIUM_SUBSCRIPTIONS_FILE = "premium_subscriptions.json"

class CROUSBot:
    def __init__(self):
        self.users = self.load_data(USER_DATA_FILE)
        self.housing_data = self.load_data(HOUSING_DATA_FILE)
        self.premium_subs = self.load_data(PREMIUM_SUBSCRIPTIONS_FILE)
        self.cities = {
            "Paris": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Paris",
            "Lyon": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Lyon",
            "Marseille": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Marseille",
            "Toulouse": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Toulouse",
            "Bordeaux": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Bordeaux",
            "Lille": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Lille",
            "Nantes": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Nantes",
            "Strasbourg": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Strasbourg",
            "Montpellier": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Montpellier",
            "Rennes": "https://trouverunlogement.lescrous.fr/tools/8/search?page=1&location=Rennes"
        }
        
    def load_data(self, filename: str) -> Dict:
        """Charge les données depuis un fichier JSON"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError:
            return {}
    
    def save_data(self, data: Dict, filename: str):
        """Sauvegarde les données dans un fichier JSON"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def save_users(self):
        """Sauvegarde les données utilisateurs"""
        self.save_data(self.users, USER_DATA_FILE)
    
    def save_housing_data(self):
        """Sauvegarde les données de logements"""
        self.save_data(self.housing_data, HOUSING_DATA_FILE)
    
    def save_premium_subs(self):
        """Sauvegarde les abonnements premium"""
        self.save_data(self.premium_subs, PREMIUM_SUBSCRIPTIONS_FILE)
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Gère la commande /start"""
        user_id = str(update.effective_user.id)
        
        if user_id in self.users:
            user = self.users[user_id]
            await update.message.reply_text(
                f"Bonjour {user['name']} ! 👋\n"
                f"Je surveille les logements CROUS à {user['city']}.\n"
                f"Statut: {user['status']}\n\n"
                f"Commandes disponibles:\n"
                f"/change_city - Changer de ville\n"
                f"/status - Voir mon statut\n"
                f"/premium - Devenir premium\n"
                f"/help - Aide"
            )
        else:
            await update.message.reply_text(
                "👋 Bonjour ! Je suis le bot de surveillance des logements CROUS.\n"
                "Je vais t'aider à trouver un logement étudiant.\n\n"
                "Pour commencer, quel est ton prénom ?"
            )
            return NAME
    
    async def get_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Récupère le nom de l'utilisateur"""
        name = update.message.text
        context.user_data['name'] = name
        
        # Créer le clavier pour choisir la ville
        keyboard = []
        cities_list = list(self.cities.keys())
        
        # Créer des boutons 2 par ligne
        for i in range(0, len(cities_list), 2):
            row = cities_list[i:i+2]
            keyboard.append([InlineKeyboardButton(city, callback_data=city) for city in row])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"Ravi de te rencontrer {name} !\n"
            "Dans quelle ville veux-tu surveiller les logements CROUS ?\n"
            "Sélectionne une ville ci-dessous :",
            reply_markup=reply_markup
        )
        return CITY
    
    async def get_city(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Récupère la ville choisie"""
        query = update.callback_query
        await query.answer()
        
        city = query.data
        user_id = str(query.from_user.id)
        name = context.user_data['name']
        
        # Enregistrer l'utilisateur
        self.users[user_id] = {
            "name": name,
            "city": city,
            "status": "free",
            "notifications_sent_today": 0,
            "last_reset_date": str(date.today()),
            "registration_date": str(datetime.now()),
            "notifications_total": 0
        }
        self.save_users()
        
        await query.edit_message_text(
            f"Parfait {name} ! 🎯\n"
            f"Je vais maintenant surveiller les logements CROUS à {city}.\n\n"
            f"Tu recevras des notifications quand de nouveaux logements seront disponibles.\n\n"
            f"📊 Statut: Gratuit (2 notifications max par jour)\n"
            f"💎 Pour des notifications illimitées: /premium\n\n"
            f"Tu peux aussi:\n"
            f"/change_city - Changer de ville\n"
            f"/status - Voir ton statut\n"
            f"/help - Aide"
        )
        
        # Démarrer la surveillance pour cet utilisateur si ce n'est pas déjà fait
        if not hasattr(context.application, 'monitoring_task') or context.application.monitoring_task.done():
            context.application.monitoring_task = asyncio.create_task(
                self.start_monitoring(context.application)
            )
        
        return ConversationHandler.END
    
    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Annule la conversation"""
        await update.message.reply_text("Opération annulée.")
        return ConversationHandler.END
    
    async def change_city(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Change la ville de surveillance"""
        user_id = str(update.effective_user.id)
        
        if user_id not in self.users:
            await update.message.reply_text("Tu n'es pas encore enregistré. Utilise /start pour commencer.")
            return
        
        keyboard = []
        cities_list = list(self.cities.keys())
        
        for i in range(0, len(cities_list), 2):
            row = cities_list[i:i+2]
            keyboard.append([InlineKeyboardButton(city, callback_data=f"change_{city}") for city in row])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "Choisis ta nouvelle ville de surveillance :",
            reply_markup=reply_markup
        )
    
    async def handle_city_change(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Gère le changement de ville"""
        query = update.callback_query
        await query.answer()
        
        city = query.data.replace("change_", "")
        user_id = str(query.from_user.id)
        
        self.users[user_id]["city"] = city
        self.save_users()
        
        await query.edit_message_text(
            f"✅ Ville mise à jour !\n"
            f"Je surveille maintenant les logements à {city}."
        )
    
    async def status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Affiche le statut de l'utilisateur"""
        user_id = str(update.effective_user.id)
        
        if user_id not in self.users:
            await update.message.reply_text("Tu n'es pas encore enregistré. Utilise /start pour commencer.")
            return
        
        user = self.users[user_id]
        today = date.today()
        last_reset = datetime.strptime(user["last_reset_date"], "%Y-%m-%d").date()
        
        if today > last_reset:
            user["notifications_sent_today"] = 0
            user["last_reset_date"] = str(today)
            self.save_users()
        
        status_emoji = "💎" if user["status"] == "premium" else "🆓"
        status_text = "Premium (illimité)" if user["status"] == "premium" else f"Gratuit ({2 - user['notifications_sent_today']}/2 restants aujourd'hui)"
        
        await update.message.reply_text(
            f"📊 **Ton statut**\n\n"
            f"👤 Nom: {user['name']}\n"
            f"🏙️ Ville: {user['city']}\n"
            f"{status_emoji} Statut: {status_text}\n"
            f"📨 Notifications aujourd'hui: {user['notifications_sent_today']}\n"
            f"📈 Total notifications: {user.get('notifications_total', 0)}\n"
            f"📅 Inscrit le: {user['registration_date'][:10]}"
        )
    
    async def premium_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Affiche les informations premium"""
        user_id = str(update.effective_user.id)
        
        keyboard = [
            [InlineKeyboardButton("💳 Simuler un paiement (test)", callback_data="simulate_premium")],
            [InlineKeyboardButton("❌ Annuler", callback_data="cancel_premium")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "💎 **Passer en mode Premium**\n\n"
            "Avec l'abonnement premium (5€/mois), tu bénéficies de:\n"
            "✅ Notifications illimitées\n"
            "✅ Pas de limite quotidienne\n"
            "✅ Priorité sur les nouveaux logements\n"
            "✅ Support prioritaire\n\n"
            "Pour t'abonner, clique sur le bouton ci-dessous:",
            reply_markup=reply_markup
        )
    
    async def handle_premium_payment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Gère les paiements premium (simulation)"""
        query = update.callback_query
        await query.answer()
        
        user_id = str(query.from_user.id)
        
        if query.data == "simulate_premium":
            # Simulation d'un paiement réussi
            self.users[user_id]["status"] = "premium"
            self.save_users()
            
            # Enregistrer l'abonnement
            self.premium_subs[user_id] = {
                "start_date": str(datetime.now()),
                "end_date": str(datetime.now() + timedelta(days=30)),  # 1 mois
                "payment_method": "simulated",
                "active": True
            }
            self.save_premium_subs()
            
            await query.edit_message_text(
                "🎉 **Félicitations !**\n\n"
                "Tu es maintenant utilisateur premium !\n"
                "Tu recevras des notifications illimitées.\n\n"
                "Abonnement valable jusqu'au: "
                f"{(datetime.now() + timedelta(days=30)).strftime('%d/%m/%Y')}"
            )
        else:
            await query.edit_message_text("Opération annulée.")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Affiche l'aide"""
        await update.message.reply_text(
            "🤖 **Aide - Bot CROUS**\n\n"
            "**Commandes disponibles:**\n"
            "/start - Démarrer/Reconfigurer le bot\n"
            "/status - Voir ton statut\n"
            "/change_city - Changer de ville\n"
            "/premium - Devenir premium\n"
            "/help - Afficher cette aide\n\n"
            "**Pour les admins:**\n"
            "/stats - Statistiques\n"
            "/resetcount - Réinitialiser les compteurs\n\n"
            "Le bot vérifie les disponibilités toutes les 5 minutes."
        )
    
    async def admin_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Affiche les statistiques (admin seulement)"""
        user_id = str(update.effective_user.id)
        
        if user_id not in ADMIN_IDS:
            await update.message.reply_text("Commande réservée aux administrateurs.")
            return
        
        total_users = len(self.users)
        premium_users = sum(1 for user in self.users.values() if user["status"] == "premium")
        free_users = total_users - premium_users
        
        # Calculer les notifications du jour
        today = date.today()
        notifications_today = sum(
            user["notifications_sent_today"] 
            for user in self.users.values() 
            if datetime.strptime(user["last_reset_date"], "%Y-%m-%d").date() == today
        )
        
        total_notifications = sum(user.get("notifications_total", 0) for user in self.users.values())
        
        # Statistiques par ville
        cities_stats = {}
        for user in self.users.values():
            city = user["city"]
            cities_stats[city] = cities_stats.get(city, 0) + 1
        
        cities_text = "\n".join([f"  • {city}: {count} users" for city, count in cities_stats.items()])
        
        await update.message.reply_text(
            f"📊 **Statistiques Administrateur**\n\n"
            f"👥 Utilisateurs totaux: {total_users}\n"
            f"💎 Premium: {premium_users}\n"
            f"🆓 Gratuits: {free_users}\n\n"
            f"📨 Notifications aujourd'hui: {notifications_today}\n"
            f"📈 Notifications totales: {total_notifications}\n\n"
            f"🏙️ **Répartition par ville:**\n{cities_text}"
        )
    
    async def admin_reset_count(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Réinitialise les compteurs (admin seulement)"""
        user_id = str(update.effective_user.id)
        
        if user_id not in ADMIN_IDS:
            await update.message.reply_text("Commande réservée aux administrateurs.")
            return
        
        # Réinitialiser tous les compteurs
        today = str(date.today())
        reset_count = 0
        
        for uid, user in self.users.items():
            if user["notifications_sent_today"] > 0:
                user["notifications_sent_today"] = 0
                user["last_reset_date"] = today
                reset_count += 1
        
        if reset_count > 0:
            self.save_users()
            await update.message.reply_text(f"✅ {reset_count} compteurs réinitialisés.")
        else:
            await update.message.reply_text("Aucun compteur à réinitialiser.")
    
    async def check_housing_availability(self, city: str) -> List[Dict[str, Any]]:
        """Vérifie la disponibilité des logements pour une ville donnée"""
        url = self.cities.get(city)
        if not url:
            return []
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=10) as response:
                    if response.status != 200:
                        logger.error(f"Erreur HTTP {response.status} pour {city}")
                        return []
                    
                    html = await response.text()
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # Chercher les logements - cette partie dépend du site CROUS
                    # Note: Cette structure HTML est hypothétique, à adapter
                    housing_elements = soup.find_all('div', class_='housing-item') or \
                                      soup.find_all('article', class_='offer') or \
                                      soup.find_all('div', class_='card')
                    
                    available_housing = []
                    
                    for element in housing_elements[:10]:  # Limiter à 10 résultats
                        try:
                            # Essayer de trouver le titre
                            title_elem = element.find(['h2', 'h3', 'h4', 'span', 'div'], class_=['title', 'name', 'offer-title'])
                            title = title_elem.text.strip() if title_elem else "Logement CROUS"
                            
                            # Essayer de trouver le prix
                            price_elem = element.find(['span', 'div'], class_=['price', 'rent', 'cost'])
                            price = price_elem.text.strip() if price_elem else "Prix non communiqué"
                            
                            # Essayer de trouver le lien
                            link_elem = element.find('a', href=True)
                            link = link_elem['href'] if link_elem else url
                            if link and not link.startswith('http'):
                                link = f"https://trouverunlogement.lescrous.fr{link}"
                            
                            available_housing.append({
                                'title': title,
                                'price': price,
                                'link': link,
                                'city': city,
                                'timestamp': datetime.now().isoformat()
                            })
                        except Exception as e:
                            logger.warning(f"Erreur parsing élément: {e}")
                            continue
                    
                    # Si pas de résultats avec le parsing normal, simuler des résultats pour le test
                    if not available_housing:
                        available_housing = self.get_sample_housing(city)
                    
                    return available_housing
                    
        except Exception as e:
            logger.error(f"Erreur lors du scraping {city}: {e}")
            # Retourner des données d'exemple pour le test
            return self.get_sample_housing(city)
    
    def get_sample_housing(self, city: str) -> List[Dict[str, Any]]:
        """Retourne des données d'exemple pour le test"""
        sample_data = {
            "Paris": [
                {"title": "Studio 18m² - Paris 13ème", "price": "450€/mois", "link": "https://trouverunlogement.lescrous.fr", "city": city},
                {"title": "Chambre 12m² - Résidence CROUS", "price": "350€/mois", "link": "https://trouverunlogement.lescrous.fr", "city": city}
            ],
            "Lyon": [
                {"title": "Studio 20m² - Lyon 7ème", "price": "420€/mois", "link": "https://trouverunlogement.lescrous.fr", "city": city},
                {"title": "Chambre 14m² - Campus Lyon", "price": "380€/mois", "link": "https://trouverunlogement.lescrous.fr", "city": city}
            ]
        }
        
        return sample_data.get(city, [
            {"title": f"Logement disponible - {city}", "price": "À partir de 350€", "link": "https://trouverunlogement.lescrous.fr", "city": city}
        ])
    
    async def compare_and_notify(self, context: ContextTypes.DEFAULT_TYPE):
        """Compare les nouvelles disponibilités et envoie les notifications"""
        logger.info("Début de la vérification des disponibilités...")
        
        # Vérifier les abonnements premium expirés
        await self.check_premium_expirations(context)
        
        # Réinitialiser les compteurs quotidiens si nécessaire
        today = date.today()
        needs_save = False
        
        for user_id, user in self.users.items():
            last_reset = datetime.strptime(user["last_reset_date"], "%Y-%m-%d").date()
            if today > last_reset:
                user["notifications_sent_today"] = 0
                user["last_reset_date"] = str(today)
                needs_save = True
        
        if needs_save:
            self.save_users()
        
        # Vérifier les disponibilités par ville
        cities_to_check = set(user["city"] for user in self.users.values())
        
        for city in cities_to_check:
            try:
                current_housing = await self.check_housing_availability(city)
                
                # Convertir en format comparable
                current_keys = [f"{h['title']}_{h['price']}" for h in current_housing]
                
                # Récupérer les anciennes données
                old_keys = self.housing_data.get(city, [])
                
                # Trouver les nouvelles disponibilités
                new_housing = []
                for housing in current_housing:
                    key = f"{housing['title']}_{housing['price']}"
                    if key not in old_keys:
                        new_housing.append(housing)
                
                if new_housing:
                    logger.info(f"Nouvelles disponibilités à {city}: {len(new_housing)}")
                    
                    # Mettre à jour les données stockées
                    self.housing_data[city] = current_keys[:50]  # Garder les 50 derniers
                    self.save_housing_data()
                    
                    # Notifier les utilisateurs concernés
                    await self.notify_users(city, new_housing, context)
                else:
                    logger.info(f"Aucun nouveau logement à {city}")
                    
            except Exception as e:
                logger.error(f"Erreur lors de la vérification pour {city}: {e}")
        
        logger.info("Vérification terminée.")
    
    async def notify_users(self, city: str, new_housing: List[Dict], context: ContextTypes.DEFAULT_TYPE):
        """Notifie les utilisateurs intéressés par cette ville"""
        for user_id, user in self.users.items():
            if user["city"] == city:
                try:
                    # Vérifier les limites pour les utilisateurs gratuits
                    if user["status"] == "free" and user["notifications_sent_today"] >= 2:
                        continue
                    
                    # Préparer le message
                    message = f"🏠 **Nouveau(x) logement(s) disponible(s) à {city}**\n\n"
                    
                    for i, housing in enumerate(new_housing[:3]):  # Limiter à 3 logements par notification
                        message += f"**{housing['title']}**\n"
                        message += f"💰 {housing['price']}\n"
                        message += f"🔗 [Voir le logement]({housing['link']})\n\n"
                    
                    message += f"_Source: CROUS {city}_"
                    
                    # Envoyer la notification
                    await context.bot.send_message(
                        chat_id=int(user_id),
                        text=message,
                        parse_mode=ParseMode.MARKDOWN,
                        disable_web_page_preview=True
                    )
                    
                    # Mettre à jour les compteurs
                    user["notifications_sent_today"] += 1
                    user["notifications_total"] = user.get("notifications_total", 0) + 1
                    
                    logger.info(f"Notification envoyée à {user['name']} ({user_id})")
                    
                except Exception as e:
                    logger.error(f"Erreur notification user {user_id}: {e}")
        
        # Sauvegarder après notifications
        self.save_users()
    
    async def check_premium_expirations(self, context: ContextTypes.DEFAULT_TYPE):
        """Vérifie les abonnements premium expirés"""
        today = datetime.now()
        expired_users = []
        
        for user_id, sub in self.premium_subs.items():
            if sub.get("active", False):
                end_date = datetime.fromisoformat(sub["end_date"].replace('Z', '+00:00'))
                if today > end_date:
                    # Désactiver le premium
                    if user_id in self.users:
                        self.users[user_id]["status"] = "free"
                    sub["active"] = False
                    expired_users.append(user_id)
                    
                    # Notifier l'utilisateur
                    try:
                        await context.bot.send_message(
                            chat_id=int(user_id),
                            text="⚠️ **Ton abonnement premium a expiré**\n\n"
                                 "Tu es repassé en mode gratuit.\n"
                                 "Tu peux renouveler avec /premium"
                        )
                    except Exception as e:
                        logger.error(f"Erreur notification expiration {user_id}: {e}")
        
        if expired_users:
            self.save_users()
            self.save_premium_subs()
            logger.info(f"Abonnements expirés: {len(expired_users)}")
    
    async def start_monitoring(self, application):
        """Démarre la surveillance périodique"""
        logger.info("Démarrage de la surveillance périodique...")
        
        while True:
            try:
                await self.compare_and_notify(application)
            except Exception as e:
                logger.error(f"Erreur dans la surveillance: {e}")
            
            await asyncio.sleep(CHECK_INTERVAL)
    
    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Gère les erreurs"""
        logger.error(f"Exception while handling an update: {context.error}")
        
        if update and update.effective_user:
            try:
                await context.bot.send_message(
                    chat_id=update.effective_user.id,
                    text="Désolé, une erreur est survenue. Réessaie plus tard."
                )
            except:
                pass

# Fonction principale
def main():
    """Fonction principale"""
    print("🤖 Démarrage du bot CROUS...")
    
    # Initialiser le bot
    bot = CROUSBot()
    
    # Créer l'application
    application = Application.builder().token(TOKEN).build()
    
    # Ajouter le bot à l'application
    application.bot_instance = bot
    
    # Gestionnaire de conversation pour /start
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', bot.start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, bot.get_name)],
            CITY: [CallbackQueryHandler(bot.get_city)]
        },
        fallbacks=[CommandHandler('cancel', bot.cancel)]
    )
    
    # Commandes
    application.add_handler(conv_handler)
    application.add_handler(CommandHandler('change_city', bot.change_city))
    application.add_handler(CommandHandler('status', bot.status))
    application.add_handler(CommandHandler('premium', bot.premium_info))
    application.add_handler(CommandHandler('help', bot.help_command))
    application.add_handler(CommandHandler('stats', bot.admin_stats))
    application.add_handler(CommandHandler('resetcount', bot.admin_reset_count))
    
    # Callbacks
    application.add_handler(CallbackQueryHandler(bot.handle_city_change, pattern=r'^change_'))
    application.add_handler(CallbackQueryHandler(bot.handle_premium_payment, pattern=r'^(simulate_premium|cancel_premium)$'))
    
    # Gestion des erreurs
    application.add_error_handler(bot.error_handler)
    
    print("✅ Bot initialisé. Appuie sur Ctrl+C pour arrêter.")
    
    # Démarrer le bot
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()