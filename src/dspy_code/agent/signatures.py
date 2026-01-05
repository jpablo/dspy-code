import dspy


class CodingAgentSignature(dspy.Signature):
    """You are an expert AI coding assistant.

    Complete the user's task by reading files, making edits, and running commands as needed.
    Think step by step. Use tools to gather information before making changes.
    When editing files, read them first to understand the context.
    """

    task: str = dspy.InputField(desc="The coding task to complete")
    cwd: str = dspy.InputField(desc="Current working directory")
    result: str = dspy.OutputField(desc="Summary of what was accomplished")
