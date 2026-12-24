import { describe, expect, it } from "vitest";
import { courseLabel, fullCourseLabel, topicLabel } from "./labels";

describe("course labels", () => {
  it("names a course from its directory", () => {
    expect(courseLabel("machine_learning")).toBe("Machine learning");
  });

  it("names the topic a course is grouped under", () => {
    expect(topicLabel("agentic_engineering/coding_agents/01_model.md")).toBe("Agentic engineering");
    expect(topicLabel("a_b/c_d/e_f/01_x.md")).toBe("A b / C d");
    expect(topicLabel("machine_learning/01_gbm.md")).toBeUndefined();
  });

  it("prefixes the topic where it is not shown separately", () => {
    expect(fullCourseLabel("coding_agents", "agentic_engineering/coding_agents/01_model.md")).toBe(
      "Agentic engineering / Coding agents",
    );
    expect(fullCourseLabel("machine_learning", "machine_learning/01_gbm.md")).toBe(
      "Machine learning",
    );
  });
});
