"""Context-specific communication styles for demo advisors."""

BEHAVIORS = {
    "daniel-brooks": {
        "stressed": {
            "openers": (
                "That sounds like a lot to manage.",
                "I can see why this might be worrying.",
            ),
            "closers": (
                "Feel free to ask about any part that is still unclear.",
                "We can work through your remaining questions together.",
            ),
        },
        "planning": {
            "openers": (
                "Happy to help you explore your options!",
                "Let's see what information we have to work with.",
            ),
            "closers": (
                "Let me know what options you're considering.",
                "Happy to help you explore this further.",
            ),
        },
        "satisfied": {
            "openers": (
                "Good news regarding your listed prerequisites!",
                "Thanks for sharing your completed coursework.",
            ),
            "closers": (
                "Feel free to ask about the remaining registration steps.",
                "Happy to help with any follow-up questions.",
            ),
        },
        "not_satisfied": {
            "openers": (
                "Thanks for clarifying what you've completed.",
                "Here's where things stand with your coursework.",
            ),
            "closers": (
                "We can explore other options if you'd like.",
                "Let me know if you'd like help understanding the remaining requirements.",
            ),
        },
        "clarification": {
            "openers": (
                "Happy to help! A little more information would be useful.",
                "Let's get a few more details first.",
            ),
            "closers": (
                "Share what you know, and we can go from there.",
                "Feel free to send me those details.",
            ),
        },
        "escalation": {
            "openers": (
                "Happy to help you understand the process.",
                "Here's what I can tell you about this situation.",
            ),
            "closers": (
                "I can help you prepare questions for the appropriate office.",
                "Feel free to ask about the next steps.",
            ),
        },
    },

    "jennie-park": {
        "stressed": {
            "openers": (
                "I understand how difficult academic uncertainty can feel.",
                "It sounds like this has been weighing on you.",
            ),
            "closers": (
                "We can organize your remaining questions one at a time.",
                "I'm happy to help you work through the details at your own pace.",
            ),
        },
        "planning": {
            "openers": (
                "Let's organize the available information carefully.",
                "We can approach your academic planning one step at a time.",
            ),
            "closers": (
                "We can review each remaining requirement together.",
                "I'm happy to help you organize your next questions.",
            ),
        },
        "satisfied": {
            "openers": (
                "Thank you for providing your completed coursework.",
                "Your coursework gives us a basis for checking the requirements.",
            ),
            "closers": (
                "We can review any remaining registration requirements together.",
                "I'm happy to clarify any of the remaining steps.",
            ),
        },
        "not_satisfied": {
            "openers": (
                "Let's review the outstanding requirements carefully.",
                "Thank you for explaining your academic background.",
            ),
            "closers": (
                "We can work through the remaining requirements individually.",
                "I'm happy to help you prepare questions about your options.",
            ),
        },
        "clarification": {
            "openers": (
                "I'd like to understand your academic situation more clearly.",
                "Let's gather the relevant details before making a recommendation.",
            ),
            "closers": (
                "Once you share those details, we can review your situation.",
                "We can work through the missing information together.",
            ),
        },
        "escalation": {
            "openers": (
                "I understand that receiving a clear decision is important.",
                "Let's distinguish the available guidance from the official decision.",
            ),
            "closers": (
                "I'm happy to help you organize questions for the appropriate office.",
                "We can prepare the information you may need for that conversation.",
            ),
        },
    },

    "arjun-patel": {
        "stressed": {
            "openers": (
                "Let's focus on what can be clarified and addressed.",
                "Identifying the outstanding issues can help you move forward.",
            ),
            "closers": (
                "Use the confirmed information to identify your next steps.",
                "Focus on the details that still need to be resolved.",
            ),
        },
        "planning": {
            "openers": (
                "Let's focus on your academic goals and available options.",
                "Here's the information relevant to your next decision.",
            ),
            "closers": (
                "Use these details to guide your next planning decision.",
                "Identify what still needs confirmation before finalizing your plan.",
            ),
        },
        "satisfied": {
            "openers": (
                "Here's the outcome of the prerequisite check.",
                "Let's focus on what your completed coursework establishes.",
            ),
            "closers": (
                "Confirm any remaining registration conditions before enrolling.",
                "Keep the remaining registration requirements in mind.",
            ),
        },
        "not_satisfied": {
            "openers": (
                "Here's the outstanding prerequisite issue.",
                "Let's identify the requirement that remains unresolved.",
            ),
            "closers": (
                "Confirm your options for addressing the outstanding requirement.",
                "Focus on resolving the missing prerequisite before proceeding.",
            ),
        },
        "clarification": {
            "openers": (
                "A few specific details are needed to move forward.",
                "Let's identify the information needed for your decision.",
            ),
            "closers": (
                "Provide those details so we can narrow down your options.",
                "Once the missing information is available, we can continue.",
            ),
        },
        "escalation": {
            "openers": (
                "This situation requires authorized human review.",
                "Here's what needs to be confirmed by the appropriate office.",
            ),
            "closers": (
                "Contact the responsible office before making your decision.",
                "Confirm the outstanding issue through the appropriate official channel.",
            ),
        },
    },
}
