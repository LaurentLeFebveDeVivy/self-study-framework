import type { Scope } from "./schedule";

/** "machine_learning" becomes "Machine learning". */
export function courseLabel(course: string): string {
  const words = course.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * The topic a course is grouped under, from its deck file:
 * "agentic_engineering/coding_agents/01_model.md" becomes "Agentic engineering".
 * Undefined for a course that is not in a topic.
 */
export function topicLabel(deckFile: string): string | undefined {
  const topics = deckFile.split("/").slice(0, -2);
  return topics.length > 0 ? topics.map(courseLabel).join(" / ") : undefined;
}

/** A course with its topic, where the topic is not shown separately. */
export function fullCourseLabel(course: string, deckFile: string): string {
  const topic = topicLabel(deckFile);
  return topic === undefined ? courseLabel(course) : `${topic} / ${courseLabel(course)}`;
}

export function chapterLabel(chapterNo: number, title: string): string {
  return `${chapterNo}. ${title}`;
}

/** A scope as URL search parameters, so a study session can be linked and reloaded. */
export function scopeParams(scope: Scope): URLSearchParams {
  const params = new URLSearchParams();
  if (scope.course !== undefined) params.set("course", scope.course);
  if (scope.chapter !== undefined) params.set("chapter", String(scope.chapter));
  if (scope.section !== undefined) params.set("section", scope.section);
  return params;
}

export function scopeFromParams(params: URLSearchParams): Scope {
  const scope: Scope = {};
  const course = params.get("course");
  const chapter = params.get("chapter");
  const section = params.get("section");
  if (course !== null) scope.course = course;
  if (chapter !== null && /^\d+$/.test(chapter)) scope.chapter = Number(chapter);
  if (section !== null) scope.section = section;
  return scope;
}
