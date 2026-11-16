from django.conf import settings
from pymongo import MongoClient

# Uso:  from cineconecta.mongo import db
#       db.contents.find_one(...)
client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=3000)
db = client[settings.MONGO_DB]
