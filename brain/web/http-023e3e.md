HTTP. Source: https://en.wikipedia.org/wiki/HTTP
HTTP (Hypertext Transfer Protocol) is an application layer protocol in the Internet protocol suite for distributed, collaborative, hypermedia information systems. HTTP is a request–response protocol in the client–server model. In HTTP/1.0, a separate TCP connection to the same server is made for every resource request.

Topics of HTTP: http, request, server, web, protocol, header, client, response.

HTTP (Hypertext Transfer Protocol) is an application layer protocol in the Internet protocol suite for distributed, collaborative, hypermedia information systems. HTTP is a request–response protocol in the client–server model. In HTTP/1.0, a separate TCP connection to the same server is made for every resource request.

An HTTP server listening on the port accepts the connection and then waits for a client's request message. The client sends its HTTP request message. Upon receiving the request the server sends back an HTTP response message, which includes header(s) plus a body if it is required.

In HTTP/1.0, the TCP/IP connection should always be closed by server after a response has been sent. As a stateless protocol, HTTP does not require the web server to retain information or status about each user for the duration of multiple requests. The following request start line specifies method GET, URI /customer/123 and protocol version HTTP/1.1:

Request is for a report of the HTTP methods that are supported for a resource. The following response start line specifies protocol version HTTP/1.1, status code 400 and reason phrase Bad Request. The following demonstrates an HTTP/1.1 request-response transaction for a server at www.example.com, port 80.
