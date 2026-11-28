// RNF17: usuario de la aplicación en MongoDB con privilegios mínimos, y validador de admins.
//
// Docker lo ejecuta con el usuario root solo en el primer arranque (volumen vacío).
// Los nombres y contraseñas vienen del .env; no están en el repositorio.
const app = db.getSiblingDB(process.env.MONGO_DB);

// Rol propio: leer, insertar, actualizar y borrar documentos, y crear colecciones e índices
// (viewing/services.py asegura sus índices al arrancar). No incluye borrar colecciones
// ni índices, cambiar validadores (collMod) ni administrar usuarios.
app.createRole({
  role: "cineconecta_app",
  privileges: [{
    resource: { db: process.env.MONGO_DB, collection: "" },
    actions: ["find", "insert", "update", "remove", "createCollection", "createIndex", "listCollections", "listIndexes"],
  }],
  roles: [],
});

app.createUser({
  user: process.env.MONGO_APP_USER,
  pwd: process.env.MONGO_APP_PASSWORD,
  roles: [{ role: "cineconecta_app", db: process.env.MONGO_DB }],
});

// admins (RF-ADM01): la base exige los campos y sus tipos.
app.createCollection("admins", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["_id", "email", "passwordHash", "role", "createdAt"],
      properties: {
        _id: { bsonType: "string" },
        email: { bsonType: "string", pattern: "^[^@\\s]+@[^@\\s]+$" },
        passwordHash: { bsonType: "string", pattern: "^\\$2[aby]\\$" },  // solo hashes bcrypt
        role: { enum: ["ADMIN"] },
        createdAt: { bsonType: "date" },
      },
    },
  },
});
app.admins.createIndex({ email: 1 }, { unique: true });
