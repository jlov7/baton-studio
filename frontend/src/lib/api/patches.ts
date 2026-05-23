import { get, post } from "./client";
import type {
  CommitPatchRequest,
  CommitPatchResponse,
  PatchDetail,
  ProposePatchRequest,
  ProposePatchResponse,
} from "./types";

export function listPatches(missionId: string) {
  return get<PatchDetail[]>(`/missions/${missionId}/patches`);
}

export function proposePatch(missionId: string, req: ProposePatchRequest) {
  return post<ProposePatchResponse>(
    `/missions/${missionId}/patches/propose`,
    req,
  );
}

export function commitPatch(missionId: string, req: CommitPatchRequest) {
  return post<CommitPatchResponse>(
    `/missions/${missionId}/patches/commit`,
    req,
  );
}
