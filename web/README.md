# React Web App for AWS

A React-based web application ready for AWS deployment.

## Setup

Install dependencies:
```bash
npm install
```

## Development

Run the development server:
```bash
npm start
```

The app will open at [http://localhost:3000](http://localhost:3000)

## Build for Production

Create an optimized production build:
```bash
npm run build
```

This creates a `build` folder with production-ready files.

## AWS Deployment Options

### 1. AWS Amplify
- Connect your Git repository
- Automatic builds and deployments
- Built-in CI/CD

### 2. AWS S3 + CloudFront
- Upload build folder to S3 bucket
- Configure bucket for static website hosting
- Add CloudFront for CDN and HTTPS

### 3. AWS Elastic Beanstalk
- Deploy Node.js application
- Automatic scaling and load balancing

### 4. AWS EC2
- Launch EC2 instance
- Install Node.js and serve the build
- Configure security groups

## Project Structure

```
web/
├── public/           # Static files
├── src/              # React source code
│   ├── App.js        # Main app component
│   ├── App.css       # App styles
│   ├── index.js      # Entry point
│   └── index.css     # Global styles
├── package.json      # Dependencies and scripts
└── README.md         # This file
```

## Next Steps

1. Install dependencies: `npm install`
2. Start developing your features
3. Build for production: `npm run build`
4. Choose an AWS deployment method
5. Deploy your application

## Learn More

- [React Documentation](https://react.dev)
- [AWS Amplify](https://aws.amazon.com/amplify/)
- [AWS S3 Static Hosting](https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteHosting.html)
