import enum


class PredictedClass(str, enum.Enum):
    WON = "WON"
    LOST = "LOST"


class OpportunityStatus(str, enum.Enum):
    POOLED = "POOLED"
    DISTRIBUTED = "DISTRIBUTED"


class TransactionReason(str, enum.Enum):
    INITIAL_ASSIGNMENT = "INITIAL_ASSIGNMENT"
    COMMISSION_REVISED = "COMMISSION_REVISED"
    CLASS_FLIPPED = "CLASS_FLIPPED"
    NODE_DELETED_REASSIGNMENT = "NODE_DELETED_REASSIGNMENT"
