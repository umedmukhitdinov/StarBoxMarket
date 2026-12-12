export default {
  async rewrites() {
    return [{source:'/@:username',destination:'/'},{source:'/api/:path*', destination:'http://api:8000/api/:path*'}]
  }
}
