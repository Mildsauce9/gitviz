"""MongoDB database connection and initialization"""
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from utils.config import Config
from utils.logger import logger


class Database:
    """Database connection manager for MongoDB"""
    
    _instance: Optional["Database"] = None
    _client: Optional[AsyncIOMotorClient] = None
    _db: Optional[AsyncIOMotorDatabase] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Database, cls).__new__(cls)
        return cls._instance
    
    async def connect(self) -> None:
        """Connect to MongoDB"""
        if self._client is not None:
            logger.info("Database already connected")
            return
        
        try:
            self._client = AsyncIOMotorClient(Config.MONGODB_URI)
            self._db = self._client[Config.MONGODB_DB_NAME]
            
            # Test connection
            await self._client.admin.command("ping")
            logger.info(f"Connected to MongoDB database: {Config.MONGODB_DB_NAME}")
            
            # Create indexes
            await self._create_indexes()
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Disconnect from MongoDB"""
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None
            logger.info("Disconnected from MongoDB")
    
    def get_db(self) -> AsyncIOMotorDatabase:
        """Get database instance"""
        if self._db is None:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._db
    
    async def _create_indexes(self) -> None:
        """Create indexes for collections"""
        try:
            db = self.get_db()
            
            # Repositories collection indexes
            repositories = db["repositories"]
            await repositories.create_index([("owner", 1), ("name", 1)], unique=True)
            
            # Analysis collection indexes
            analysis = db["analysis"]
            await analysis.create_index([("repository_id", 1), ("created_at", -1)])
            
            # ParsedMetadata collection indexes
            parsed_metadata = db["parsed_metadata"]
            await parsed_metadata.create_index([("repository_id", 1)])
            
            logger.info("Database indexes created successfully")
        except Exception as e:
            logger.error(f"Error creating indexes: {e}")


# Singleton instance
_db = Database()

# MongoDB connection URI
MONGO_URI = "mongodb://localhost:27017"

# Initialize the MongoDB client
_db_client = AsyncIOMotorClient(MONGO_URI)

# Access the database
_db = _db_client["gitviz"]  # Replace "gitviz" with your database name


# Function to get the database instance
def get_database():
    return _db
