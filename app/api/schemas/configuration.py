from pydantic import BaseModel, Field


class ConfigurationUpdate(BaseModel):
    value: str = Field(min_length=1, max_length=500)


class ConfigurationResponse(BaseModel):
    key: str
    value: str
    description: str
