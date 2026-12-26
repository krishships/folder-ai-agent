Convolutional neural network. Source: https://en.wikipedia.org/wiki/Convolutional_neural_network
A convolutional neural network consists of an input layer, hidden layers and an output layer. Each neuron in a neural network computes an output value by applying a specific function to the input values received from the receptive field in the previous layer. The spatial size of the output volume is a function of the input volume size W, the kernel field size K of the convolutional layer neurons, the stride S, and the amount of zero padding P on the border.

Topics of Convolutional neural network: layer, input, convolutional, network, pooling, layers, networks, neural.

Convolutional layers convolve the input and pass its result to the next layer. Although fully connected feedforward neural networks can be used to learn features and classify data, this architecture is generally impractical for larger inputs, which would require massive numbers of neurons because each pixel is a relevant input feature.

In neural networks, each neuron receives input from some number of locations in the previous layer. In a convolutional layer, each neuron receives input from only a restricted area of the previous layer called the neuron's receptive field. Thus, in each convolutional layer, each neuron takes input from a larger area in the input than previous layers.

Convolutional networks exploit spatially local correlation by enforcing a sparse local connectivity pattern between neurons of adjacent layers: each neuron is connected to only a small region of the input volume.

Since all neurons in a single depth slice share the same parameters, the forward pass in each depth slice of the convolutional layer can be computed as a convolution of the neuron's weights with the input volume. It is common to periodically insert a pooling layer between successive convolutional layers in a CNN architecture. Neurons in a fully connected layer have connections to all activations in the previous layer, as seen in regular artificial neural networks.
