Supervised learning. Source: https://en.wikipedia.org/wiki/Supervised_learning
In machine learning, supervised learning is a type of machine learning paradigm where an algorithm learns to map input data to a specific output based on example input-output pairs. But if the true function is highly complex, then the function will only be able to learn with a large amount of training data paired with a "flexible" learning algorithm with low bias and high variance. Given a set of N training examples of the form {,..., } such that xi is the feature vector of the i-th example and yi is its label, a learning algorithm seeks a function g:X→Y, where X is the input space and Y is the output space.

Topics of Supervised learning: learning, training, function, data, algorithm, input, supervised, output.

Run the learning algorithm on the gathered training set. A learning algorithm is biased for a particular input x if, when trained on each of these data sets, it is systematically incorrect when predicting the correct output for x.

A learning algorithm has high variance for a particular input x if it predicts different output values when trained on different training sets. But if the learning algorithm is too flexible, it will fit each training data set differently, and hence have high variance. If the true function is simple, then an "inflexible" learning algorithm with high bias and low variance will be able to learn it from a small amount of data.

If the desired output values are often incorrect, then the learning algorithm should not attempt to find a function that exactly matches the training examples. In practice, there are several approaches to alleviate noise in the output values such as early stopping to prevent overfitting as well as detecting and removing the noisy training examples prior to training the supervised learning algorithm.

In empirical risk minimization, the supervised learning algorithm seeks the function g that minimizes R. Semi-supervised learning or weak supervision: the desired output values are provided only for a subset of the training data.
