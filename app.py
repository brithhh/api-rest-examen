from flask import Flask, request, jsonify
from pymongo import MongoClient, DESCENDING
from bson.objectid import ObjectId
from bson.errors import InvalidId
from datetime import datetime
import os

app = Flask(__name__)

# Configuracion del URI de MongoDB
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["Last_Exam"]
articles_col = db["articles"]

# ---------- Helpers ----------
def objid_or_400(id_str):
    try:
        return ObjectId(id_str)
    except Exception:
        return None

def article_to_json(doc):

    return {
        "id": str(doc.get("_id")),
        "title": doc.get("title"),
        "description": doc.get("description"),
        "body": doc.get("body"),
        "author": doc.get("author"),
        "date": doc.get("date").isoformat() if doc.get("date") else None,
        "comments": [
            {
                "comment": c.get("comment"),
                "author": c.get("author"),
                "date": c.get("date").isoformat() if c.get("date") else None
            } for c in (doc.get("comments") or [])
        ]
    }

# ---------- Endpoints ----------
@app.route("/", methods=["GET"])
def about_app():
    return jsonify({
        "app": "API-Rest de artículos (ITI-321)",
        "description": "API para crear, listar, modificar y comentar artículos (MongoDB).",
        "endpoints": ["/", "/author", "/article", "/article/<id>", "/comment"]
    }), 200

@app.route("/author", methods=["GET"])
def about_author():
    return jsonify({
        "author_name": "Brithanny Lobo",
        "course": "ITI-321 - Programación II",
        "instructor": "Jorge Ruiz (york)"
    }), 200

@app.route("/article", methods=["POST"])
def create_article():
    data = request.get_json(force=True)
    # campos requeridos
    for f in ("title", "description", "body", "author"):
        if f not in data or not isinstance(data[f], str) or not data[f].strip():
            return jsonify({"error": f"Campo requerido: {f}"}), 400

    article = {
        "title": data["title"].strip(),
        "description": data["description"].strip(),
        "body": data["body"].strip(),
        "author": data["author"].strip(),
        "date": datetime.utcnow(),
        "comments": []  # debe inicializarse como vector vacío
    }
    res = articles_col.insert_one(article)
    created = articles_col.find_one({"_id": res.inserted_id})
    return jsonify(article_to_json(created)), 201

@app.route("/article", methods=["GET"])
def list_articles():
    # listar todos ordenados por date descendente
    cursor = articles_col.find().sort("date", DESCENDING)
    docs = [article_to_json(d) for d in cursor]
    return jsonify(docs), 200

@app.route("/article/<id>", methods=["GET"])
def get_article(id):
    oid = objid_or_400(id)
    if not oid:
        return jsonify({"error": "ID inválido"}), 400
    doc = articles_col.find_one({"_id": oid})
    if not doc:
        return jsonify({"error": "Artículo no encontrado"}), 404
    return jsonify(article_to_json(doc)), 200

@app.route("/article", methods=["PUT"])
def update_article_body():
    # según la especificación: modificar SOLO el body
    data = request.get_json(force=True)
    id_str = data.get("id")
    new_body = data.get("body")
    if not id_str or not new_body:
        return jsonify({"error": "Se requieren 'id' y 'body'"}), 400
    oid = objid_or_400(id_str)
    if not oid:
        return jsonify({"error": "ID inválido"}), 400

    result = articles_col.update_one(
        {"_id": oid},
        {"$set": {"body": new_body, "date": datetime.utcnow()}} 
    )
    if result.matched_count == 0:
        return jsonify({"error": "Artículo no encontrado"}), 404
    doc = articles_col.find_one({"_id": oid})
    return jsonify(article_to_json(doc)), 200

@app.route("/article", methods=["DELETE"])
def delete_article():
    data = request.get_json(force=True)
    id_str = data.get("id")
    if not id_str:
        return jsonify({"error": "Se requiere campo 'id'"}), 400
    oid = objid_or_400(id_str)
    if not oid:
        return jsonify({"error": "ID inválido"}), 400
    result = articles_col.delete_one({"_id": oid})
    if result.deleted_count == 0:
        return jsonify({"error": "Artículo no encontrado"}), 404
    return jsonify({"deleted": id_str}), 200

@app.route("/comment", methods=["POST"])
def add_comment():
    data = request.get_json(force=True)
    id_str = data.get("id")
    comment_text = data.get("comment")
    comment_author = data.get("author")
    if not all([id_str, comment_text, comment_author]):
        return jsonify({"error": "Se requieren 'id', 'comment' y 'author'"}), 400
    oid = objid_or_400(id_str)
    if not oid:
        return jsonify({"error": "ID inválido"}), 400

    comment_obj = {
        "comment": comment_text,
        "author": comment_author,
        "date": datetime.utcnow()
    }
    result = articles_col.update_one({"_id": oid}, {"$push": {"comments": comment_obj}})
    if result.matched_count == 0:
        return jsonify({"error": "Artículo no encontrado"}), 404
    doc = articles_col.find_one({"_id": oid})
    return jsonify(article_to_json(doc)), 200

# Run
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
