Stochastic gradient descent. Source: https://en.wikipedia.org/wiki/Stochastic_gradient_descent
Stochastic gradient descent is an iterative method for optimizing an objective function with suitable smoothness properties. Today, stochastic gradient descent has become an important optimization method in machine learning. AdaGrad is a modified stochastic gradient descent algorithm with per-parameter learning rate, first published in 2011.

Topics of Stochastic gradient descent: gradient, stochastic, descent, learning, rate, function, algorithm, sgd.

In pseudocode, stochastic gradient descent can be presented as:

Stochastic gradient descent competes with the L-BFGS algorithm, which is also widely used. Another stochastic gradient descent algorithm is the least mean squares adaptive filter. Many improvements on the basic stochastic gradient descent algorithm have been proposed and used.

As mentioned earlier, classical stochastic gradient descent is generally sensitive to learning rate η. Classical stochastic gradient descent proceeds as follows: That is, the update is the same as for ordinary stochastic gradient descent, but the algorithm also keeps track of

=== Sign-based stochastic gradient descent === For small learning rate η stochastic gradient descent n∈ℕ0 can be viewed as a discretization of the gradient flow ODE
