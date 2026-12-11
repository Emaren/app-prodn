export type RadioRatingBinding = {
  expectedAssetPublicId: string;
  expectedStationStartedAt: string;
};

const MEDIA = /^\/api\/radio\/station\/audio\/([0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})$/;
export function radioRatingBinding(mediaUrl: string | null, epoch: string | null): RadioRatingBinding | null {
  const id = mediaUrl?.match(MEDIA)?.[1];
  if (!id || !epoch) return null;
  const time = new Date(epoch);
  if (!Number.isFinite(time.getTime()) || time.toISOString() !== epoch) return null;
  return { expectedAssetPublicId: id, expectedStationStartedAt: epoch };
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown> : null;
}
export function ratingAckMatches(payload: unknown, binding: RadioRatingBinding, rating: number): boolean {
  const ack = record(payload);
  const feedback = record(ack?.feedback);
  return Number.isInteger(rating) && rating >= 1 && rating <= 10 &&
    ack?.ok === true && ack.stored === true &&
    feedback?.rating === rating &&
    feedback.assetPublicId === binding.expectedAssetPublicId &&
    feedback.stationStartedAt === binding.expectedStationStartedAt;
}

/** Proposed bound read echo: never seed rollback state from an unbound response. */
export function readBoundRating(payload: unknown, binding: RadioRatingBinding): {rating: number | null} | null {
  const feedback = record(record(payload)?.feedback);
  if (!feedback || feedback.assetPublicId !== binding.expectedAssetPublicId ||
      feedback.stationStartedAt !== binding.expectedStationStartedAt) return null;
  const rating = feedback.rating;
  if (rating === null) return {rating};
  return typeof rating === "number" && Number.isInteger(rating) && rating >= 1 && rating <= 10
    ? {rating} : null;
}
