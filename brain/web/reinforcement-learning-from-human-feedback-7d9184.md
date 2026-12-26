Reinforcement learning from human feedback. Source: https://en.wikipedia.org/wiki/Reinforcement_learning_from_human_feedback
In machine learning, reinforcement learning from human feedback is a technique to align an intelligent agent with human preferences. In RLHF, two different models are trained: a reward model and a reinforcement learning policy. RLHF suffers from challenges with collecting human feedback, learning a reward model, and optimizing the policy.

Topics of Reinforcement learning from human feedback: model, reward, human, rlhf, policy, feedback, learning, function.

It involves training a reward model to represent preferences, which can then be used to train other models through reinforcement learning. Therefore, RLHF seeks to train a "reward model" directly from human feedback.

RLHF can steer NLP models, in particular language models, to provide answers that align with human preferences with regard to such tasks by capturing their preferences beforehand in the reward model. Other methods tried to incorporate the feedback through more direct training—based on maximizing the reward without the use of reinforcement learning—but conceded that an RLHF-based approach would likely perform better due to the online sample generation used in RLHF during updates as well as the aforementioned KL regularization over the prior model, which mitigates overfitting to the reward function.

The reward model learns to determine what behavior is desirable based on human feedback, while the policy is guided by the reward model to determine the agent's actions. It is usually initialized with a pre-trained model, as this initializes it with an understanding of language and focuses training explicitly on learning human preferences. Similarly to the reward model, the human feedback policy is also initialized from a pre-trained model.

The policy generates responses to prompts, and each response is evaluated both on how well it matches human preferences and how similar it is to responses the model would naturally generate. Instead of learning a scalar reward function, NLHF learns a pairwise preference model and seeks a policy corresponding to a Nash equilibrium of the resulting preference game.
