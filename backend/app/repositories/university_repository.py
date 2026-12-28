from sqlalchemy import func, select
from sqlalchemy.orm import Session


class UniversityRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, model, resource_id):
        return self.db.get(model, resource_id)

    def create(self, model, values):
        resource = model(**values)

        self.db.add(resource)
        self.db.flush()
        self.db.refresh(resource)

        return resource

    def list_resources(
        self,
        model,
        filters,
        page=1,
        page_size=20,
    ):
        total = (
            self.db.scalar(select(func.count()).select_from(model).where(*filters)) or 0
        )

        statement = (
            select(model)
            .where(*filters)
            .order_by(model.name, model.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        items = self.db.scalars(statement).all()

        return items, total

    def update(self, resource, changes):
        for key, value in changes.items():
            setattr(resource, key, value)

        self.db.flush()
        self.db.refresh(resource)

        return resource
