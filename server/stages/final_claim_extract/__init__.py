STAGE_NAME = "final_claim_extract"

from server.stages.final_claim_extract.service import FinalClaimExtractService

__all__ = ["FinalClaimExtractService", "STAGE_NAME"]
